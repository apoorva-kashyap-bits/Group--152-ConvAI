"""Multi-turn task-oriented dialogue manager for Group 152."""
from datetime import date
import re
from .data import MockBankingService, TRANSACTIONS
from .reason_classifier import ReasonClassifier

REASONS = {
    "unauthorized": ["unauthorized", "not mine", "did not make", "didn't make", "without my permission", "fraud"],
    "duplicate": ["duplicate", "charged twice", "twice", "double charged"],
    "wrong_amount": ["wrong amount", "incorrect amount", "overcharged", "amount is wrong"],
    "refund_not_received": ["refund not received", "refund has not arrived", "refunded but not received"],
    "goods_not_received": ["not received", "never arrived", "didn't receive", "did not receive", "not delivered"],
}

class CardDisputeAssistant:
    """One assistant instance represents one synthetic customer conversation."""
    def __init__(self, customer_id="CUST001", service=None):
        self.customer_id = customer_id
        self.service = service or MockBankingService()
        self.reason_classifier = ReasonClassifier()
        self.reset()

    def reset(self):
        self.state = {
            "stage": "search", "selected_transaction": None, "candidates": [],
            "reason": None, "reason_description": None, "pending_confirmation": False, "last_result": None,
            "search_filters": {}
        }

    def _extract_filters(self, text):
        """Extract every supported field found in one message; filters are combined."""
        result = {}
        txn = re.search(r"\bTXN\d{4,}\b", text, re.I)
        if txn:
            result["transaction_id"] = txn.group(0).upper()
        last4 = re.search(r"(?:card|ending|last\s*4|xxxx)[^\d]*(\d{4})", text, re.I)
        if last4:
            result["card_last4"] = last4.group(1)
        date_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", text)
        if date_match:
            try:
                date.fromisoformat(date_match.group(1))
            except ValueError:
                raise ValueError("The date must be a real calendar date in YYYY-MM-DD format.")
            result["date"] = date_match.group(1)
        amount = re.search(r"(?:₹|INR|Rs\.?(?:\s*))\s*(-?[\d,]+(?:\.\d{1,2})?)", text, re.I)
        if amount:
            value = float(amount.group(1).replace(",", ""))
            if value <= 0:
                raise ValueError("The transaction amount must be greater than zero.")
            result["amount"] = value
        lower = text.lower()
        known = sorted({t.merchant for t in TRANSACTIONS}, key=len, reverse=True)
        for merchant in known:
            if merchant.lower() in lower:
                result["merchant"] = merchant
                break
        return result

    def _transaction_summary(self, txn, index=None):
        prefix = f"{index}. " if index is not None else ""
        return (f"{prefix}{txn.transaction_id} — {txn.merchant}, {txn.currency} {txn.amount:.2f}, "
                f"{txn.date}, card ending {txn.card_last4}, status {txn.status}")

    def _review(self):
        txn = self.state["selected_transaction"]
        return (f"Please review the dispute before I submit it:\n"
                f"Transaction: {self._transaction_summary(txn)}\n"
                f"Reason: {self.state['reason']}\n"
                f"Your description: {self.state['reason_description']}\n"
                "Shall I submit this dispute? Reply YES to confirm or NO to cancel. "
                "You may also say 'change reason to ...' before confirming.")

    def _search(self, text):
        try:
            filters = self._extract_filters(text)
        except ValueError as exc:
            return str(exc) + " Please correct the date or amount and try again."
        if not filters:
            return ("Please provide at least one searchable detail: transaction ID (for example TXN1001), "
                    "known merchant, amount (INR/₹), date (YYYY-MM-DD), or card's last four digits.")
        self.state["search_filters"] = filters
        try:
            matches = self.service.find_transactions(self.customer_id, **filters)
        except Exception as exc:
            return f"The transaction lookup service is temporarily unavailable ({type(exc).__name__}). Please try again."
        if not matches:
            return ("I could not find a matching transaction in this synthetic account. "
                    "Please check the supplied details; you can correct them and search again. No dispute was created.")
        self.state["candidates"] = matches
        if len(matches) > 1:
            self.state["stage"] = "choose"
            lines = ["I found more than one matching transaction. Which one do you want to dispute?"]
            lines.extend(self._transaction_summary(t, i) for i, t in enumerate(matches, 1))
            lines.append("Reply with the list number or exact transaction ID. You can also provide more details to narrow the list.")
            return "\n".join(lines)
        self.state["selected_transaction"] = matches[0]
        self.state["stage"] = "reason"
        return ("I found this transaction:\n" + self._transaction_summary(matches[0]) +
                "\nWhat is the reason for disputing it?")

    def _choose(self, text):
        candidates = self.state["candidates"]
        txn_id = re.search(r"\bTXN\d{4,}\b", text, re.I)
        selected = None
        if txn_id:
            selected = next((t for t in candidates if t.transaction_id.lower() == txn_id.group(0).lower()), None)
        if selected is None:
            number = re.fullmatch(r"\s*(?:option\s*)?(\d+)\s*\.?\s*", text, re.I)
            if number:
                idx = int(number.group(1)) - 1
                if 0 <= idx < len(candidates):
                    selected = candidates[idx]
        if selected is None:
            try:
                filters = self._extract_filters(text)
            except ValueError as exc:
                return str(exc)
            if filters:
                try:
                    refined = self.service.find_transactions(self.customer_id, **filters)
                except Exception as exc:
                    return f"The lookup service failed while narrowing the choices ({type(exc).__name__}). Please try again."
                refined = [t for t in refined if t in candidates]
                if len(refined) == 1:
                    selected = refined[0]
                elif len(refined) > 1:
                    self.state["candidates"] = refined
                    return "That still matches multiple transactions. Please give the transaction ID or list number."
        if selected is None:
            return "I couldn't identify that choice. Please enter a valid list number or one of the transaction IDs shown, or add a detail to narrow the choices."
        self.state["selected_transaction"] = selected
        self.state["candidates"] = []
        self.state["stage"] = "reason"
        return "Selected:\n" + self._transaction_summary(selected) + "\nWhat is the reason for disputing it?"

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
            self.state["reason_description"] = None
            self.state["candidates"] = []
            self.state["search_filters"] = {}
            self.state["pending_confirmation"] = False
            return "I cleared the previous transaction and its reason. Please provide the other transaction's details."
        stage = self.state["stage"]
        if stage == "search":
            return self._search(text)
        if stage == "choose":
            return self._choose(text)
        if stage == "reason":
            return self._reason(text)
        if stage == "confirm":
            return self._confirm(text)
        self.reset()
        return "The conversation state was invalid and has been reset. Please provide transaction details again."
