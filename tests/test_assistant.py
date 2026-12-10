import unittest
from dispute_assistant.assistant import CardDisputeAssistant
from dispute_assistant.data import MockBankingService
from dispute_assistant.reason_classifier import ReasonClassifier

class FailingLookupService(MockBankingService):
    def find_transactions(self, *args, **kwargs):
        raise RuntimeError("simulated lookup outage")

class FailingWriteService(MockBankingService):
    def create_dispute(self, *args, **kwargs):
        raise RuntimeError("simulated write outage")

class ReasonClassifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.classifier = ReasonClassifier()

    def test_tfidf_reason_classifier(self):
        examples = {
            "unauthorized transaction": "unauthorized",
            "duplicate charge": "duplicate",
            "this is a duplicate payment": "duplicate",
            "refund not received": "refund_not_received",
            "goods not received": "goods_not_received",
            "wrong amount": "wrong_amount",
        }
        for text, expected in examples.items():
            with self.subTest(text=text):
                self.assertEqual(self.classifier.classify(text), expected)

    def test_tfidf_abstains_for_unrelated_and_negated_reasons(self):
        for text in ["tell me the weather", "I was not charged twice"]:
            with self.subTest(text=text):
                self.assertIsNone(self.classifier.classify(text))

class AssistantTests(unittest.TestCase):
    def setUp(self):
        self.bot = CardDisputeAssistant("CUST001")

    def test_unique_transaction_and_submit(self):
        self.assertIn("What is the reason", self.bot.process("TXN1002"))
        self.assertIn("Please review", self.bot.process("unauthorized transaction"))
        result = self.bot.process("YES")
        self.assertIn("Case ID: DSP-", result)
        self.assertIn("SUBMITTED", result)

    def test_ambiguous_merchant_requires_selection(self):
        response = self.bot.process("Metro Mart")
        self.assertIn("more than one", response)
        self.assertIn("TXN1001", response)
        response = self.bot.process("2")
        self.assertIn("TXN1003", response)
        self.assertIn("What is the reason", response)

    def test_no_matching_transaction(self):
        response = self.bot.process("TXN9999")
        self.assertIn("could not find", response)
        self.assertEqual(self.bot.state["stage"], "search")

    def test_missing_search_details(self):
        self.assertIn("Please provide at least one", self.bot.process("I want to dispute something"))

    def test_reason_needs_detail(self):
        self.bot.process("TXN1001")
        response = self.bot.process("bad")
        self.assertIn("little more detail", response)
        self.assertEqual(self.bot.state["stage"], "reason")

    def test_user_cancels_before_write(self):
        self.bot.process("TXN1001")
        self.bot.process("duplicate charge")
        response = self.bot.process("NO")
        self.assertIn("cancelled", response)
        self.assertEqual(len(self.bot.service.cases), 0)

    def test_change_transaction_clears_dependent_state(self):
        self.bot.process("TXN1001")
        self.bot.process("duplicate charge")
        response = self.bot.process("I want a different transaction")
        self.assertIn("cleared", response)
        self.assertIsNone(self.bot.state["reason"])
        self.assertIsNone(self.bot.state["selected_transaction"])

    def test_pending_transaction_is_rejected(self):
        self.bot.process("TXN1007")
        self.bot.process("unauthorized")
        response = self.bot.process("YES")
        self.assertIn("TRANSACTION_NOT_POSTED", response)
        self.assertNotIn("Case ID:", response)
        self.assertEqual(len(self.bot.service.cases), 0)

    def test_out_of_scope_help(self):
        self.assertIn("cannot access real bank accounts", self.bot.process("help"))

    def test_multiple_details_in_one_message(self):
        response = self.bot.process("Please dispute TXN1002 at QuickFuel for INR 2200 on 2026-11-21 card ending 4821")
        self.assertIn("TXN1002", response)
        self.assertEqual(self.bot.state["stage"], "reason")
        self.assertEqual(self.bot.state["search_filters"]["amount"], 2200.0)
        self.assertEqual(self.bot.state["search_filters"]["merchant"], "QuickFuel")

    def test_narrow_ambiguous_candidates_with_extra_detail(self):
        self.bot.process("Metro Mart")
        response = self.bot.process("2026-11-22")
        self.assertIn("TXN1003", response)
        self.assertEqual(self.bot.state["selected_transaction"].transaction_id, "TXN1003")

    def test_invalid_date_is_rejected(self):
        response = self.bot.process("TXN1001 on 2026-02-30")
        self.assertIn("real calendar date", response)
        self.assertEqual(self.bot.state["stage"], "search")

    def test_negative_amount_is_rejected(self):
        response = self.bot.process("TXN1001 amount INR -100")
        self.assertIn("amount must be greater than zero", response)
        self.assertEqual(self.bot.state["stage"], "search")

    def test_invalid_candidate_choice_is_rejected(self):
        self.bot.process("Metro Mart")
        response = self.bot.process("option 9")
        self.assertIn("couldn't identify", response)
        self.assertEqual(self.bot.state["stage"], "choose")

    def test_change_transaction_clears_search_filters(self):
        self.bot.process("TXN1001")
        self.bot.process("duplicate charge")
        self.bot.process("change transaction")
        self.assertEqual(self.bot.state["search_filters"], {})
        self.assertEqual(self.bot.state["candidates"], [])

    def test_refund_reason_is_not_classified_as_missing_goods(self):
        self.bot.process("TXN1001")
        response = self.bot.process("refund not received")
        self.assertIn("Reason: refund_not_received", response)

    def test_tfidf_reason_preserves_description_in_mock_case(self):
        self.bot.process("TXN1001")
        response = self.bot.process("the payment was taken twice")
        self.assertIn("Reason: duplicate", response)
        self.assertIn("Your description: the payment was taken twice", response)
        self.bot.process("YES")
        case = next(iter(self.bot.service.cases.values()))
        self.assertEqual(case["reason"], "duplicate")
        self.assertEqual(case["reason_description"], "the payment was taken twice")

    def test_tfidf_unrelated_or_negated_reason_does_not_advance(self):
        self.bot.process("TXN1001")
        for text in ["tell me the weather", "I was not charged twice"]:
            with self.subTest(text=text):
                self.assertIn("little more detail", self.bot.process(text))
                self.assertEqual(self.bot.state["stage"], "reason")
                self.assertEqual(len(self.bot.service.cases), 0)

    def test_tfidf_explicit_other_reason(self):
        self.bot.process("TXN1001")
        response = self.bot.process("other: the merchant misled me")
        self.assertIn("Reason: other", response)
        self.assertIn("the merchant misled me", response)

    def test_lookup_service_failure_is_reported(self):
        bot = CardDisputeAssistant("CUST001", service=FailingLookupService())
        response = bot.process("TXN1001")
        self.assertIn("lookup service is temporarily unavailable", response)
        self.assertEqual(bot.state["stage"], "search")

    def test_write_service_failure_does_not_claim_success(self):
        bot = CardDisputeAssistant("CUST001", service=FailingWriteService())
        bot.process("TXN1001")
        bot.process("duplicate charge")
        response = bot.process("YES")
        self.assertIn("service failed", response)
        self.assertNotIn("Case ID:", response)
        self.assertFalse(bot.state["last_result"]["success"])

if __name__ == "__main__":
    unittest.main()
