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
        #shreya to write
    def _normalize_reason(self, text):
#shreya to write 

    def _reason(self, text):
 #reason to be written by shreya

    def _confirm(self, text):
       #tbd by shreya 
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
