"""Rule-based, multi-turn task-oriented dialogue manager for Group 152."""
import re
from .data import MockBankingService
from .transaction_handler import TransactionHandler

REASONS = {
    "unauthorized": ["unauthorized", "not mine", "did not make", "didn't make", "without my permission", "fraud"],
    "duplicate": ["duplicate", "charged twice", "twice", "double charged"],
    "wrong_amount": ["wrong amount", "incorrect amount", "overcharged", "amount is wrong"],
    "goods_not_received": ["not received", "never arrived", "didn't receive", "did not receive", "not delivered"],
    "refund_not_received": ["refund not received", "refund has not arrived", "refunded but not received"],
}

class CardDisputeAssistant:
    """One assistant instance represents one synthetic customer conversation."""
    def __init__(self, customer_id="CUST001", service=None):
        self.customer_id = customer_id
        self.service = service or MockBankingService()
        self.transaction_handler = TransactionHandler(self.customer_id, self.service)
        self.reset()

    def reset(self):
        self.state = {
            "stage": "search", "selected_transaction": None, "candidates": [],
            "reason": None, "pending_confirmation": False, "last_result": None,
            "search_filters": {}
        }

    def _review(self):
        txn = self.state["selected_transaction"]
        return (f"Please review the dispute before I submit it:\n"
                f"Transaction: {self._transaction_summary(txn)}\n"
                f"Reason: {self.state['reason']}\n"
                f"Your description: {self.state['reason_description']}\n"
                "Shall I submit this dispute? Reply YES to confirm or NO to cancel. "
                "You may also say 'change reason to ...' before confirming.")
        
    def _normalize_reason(self, text):
         other = re.match(r"^other\s*:\s*(.+)$", text.strip(), re.I)
        if other:
            description = other.group(1).strip()
            return "other" if len(description) >= 8 else None
        return self.reason_classifier.classify(text)

    def _reason(self, text):
           reason = self._normalize_reason(text)
        if not reason:
            return ("Please explain the reason in a little more detail. Examples include unauthorized use, "
                    "a duplicate charge, an incorrect amount, goods not received, or a refund not received. "
                    "For a different reason, enter 'other:' followed by your explanation.")
        self.state["reason"] = reason
        self.state["reason_description"] = text.strip()
        self.state["stage"] = "confirm"
        self.state["pending_confirmation"] = True
        return self._review()

    def _confirm(self, text):
           low = text.strip().lower()
        if low in {"no", "n", "cancel", "don't submit", "do not submit"}:
            self.reset()
            return "The dispute was cancelled. No case was created. You can start again with transaction details."
        correction = re.match(r"^(?:change|correct|update)\s+reason\s+(?:to\s+)?(.+)$", text.strip(), re.I)
        if correction:
            reason = self._normalize_reason(correction.group(1))
            if not reason:
                return "Please provide a more detailed replacement reason. The previous reason is unchanged; nothing has been submitted."
            self.state["reason"] = reason
            self.state["reason_description"] = correction.group(1).strip()
            return "I updated the reason. " + self._review()
        if low not in {"yes", "y", "confirm", "submit"}:
            return "Please reply YES to submit or NO to cancel. You can also change the reason. No action has been taken."
        txn = self.state["selected_transaction"]
        try:
            result = self.service.create_dispute(
                self.customer_id, txn, self.state["reason"], self.state["reason_description"]
            )
        except Exception as exc:
            self.state["last_result"] = {"success": False, "error": "SERVICE_EXCEPTION", "detail": type(exc).__name__}
            self.state["pending_confirmation"] = False
            return (f"The mock banking service failed ({type(exc).__name__}). No case ID was returned. "
                    "Your details remain available; you may retry YES or cancel with NO.")
        self.state["last_result"] = result
        self.state["pending_confirmation"] = False
        if not result.get("success"):
            error = result.get("error", "UNKNOWN_ERROR")
            self.reset()
            return (f"The mock banking service did not create the dispute. Service result: {error}. "
                    "No case ID was issued.")
        case = result["case"]
        self.reset()
        return (f"Your dispute was successfully submitted to the mock banking service.\n"
                f"Case ID: {case['case_id']}\nTransaction ID: {case['transaction_id']}\n"
                f"Merchant: {case['merchant']}\nAmount: {case['currency']} {case['amount']:.2f}\n"
                f"Reason: {case['reason']}\nStatus: {case['status']}\n"
                f"Your description: {case['reason_description']}\n"
                "This is a simulated case; no real bank or card network was contacted.")

    def process(self, text):
        """Process one user turn and return the assistant's response."""
        if not isinstance(text, str) or not text.strip():
            return "Please enter a message."
        text = text.strip()
        low = text.lower()
        if low in {"help", "what can you do?", "what can you do"}:
            return ("I can search synthetic card transactions, clarify multiple matches, collect and correct a dispute reason, "
                    "and submit a mock dispute after YES. I cannot access real bank accounts or reverse payments.")
        if low in {"start over", "restart"}:
            self.reset()
            return "Conversation reset. Please provide transaction details."
        if low in {"hi", "hello", "hey"} and self.state["stage"] == "search":
            return "Hello. I can help raise a mock card transaction dispute. Share the transaction ID or other transaction details."
        if self.state["stage"] in {"reason", "confirm"} and any(
            phrase in low for phrase in ["different transaction", "change transaction", "another transaction"]
        ):
            self.state["stage"] = "search"
            self.state["selected_transaction"] = None
            self.state["reason"] = None
            self.state["candidates"] = []
            self.state["pending_confirmation"] = False
            return "I cleared the previous transaction and its reason. Please provide the other transaction's details."
        stage = self.state["stage"]
        if stage == "search":
            return self.transaction_handler._search(text, self.state)
        if stage == "choose":
            return self.transaction_handler._choose(text, self.state)
        if stage == "reason":
            return self._reason(text)
        if stage == "confirm":
            return self._confirm(text)
        self.reset()
        return "The conversation state was invalid and has been reset. Please provide transaction details again."
