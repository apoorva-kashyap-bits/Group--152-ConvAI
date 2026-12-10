"""Synthetic data and mock banking service for Group 152."""
from dataclasses import dataclass
from typing import List, Optional
import uuid

@dataclass(frozen=True)
class Transaction:
    transaction_id: str
    customer_id: str
    merchant: str
    amount: float
    currency: str
    date: str
    card_last4: str
    status: str

TRANSACTIONS = [
    Transaction("TXN1001", "CUST001", "Metro Mart", 1250.00, "INR", "2026-11-20", "4821", "POSTED"),
    Transaction("TXN1002", "CUST001", "QuickFuel", 2200.00, "INR", "2026-11-21", "4821", "POSTED"),
    Transaction("TXN1003", "CUST001", "Metro Mart", 1250.00, "INR", "2026-11-22", "4821", "POSTED"),
    Transaction("TXN1004", "CUST001", "StreamFlix", 499.00, "INR", "2026-11-23", "7734", "POSTED"),
    Transaction("TXN1005", "CUST001", "City Pharmacy", 875.50, "INR", "2026-11-24", "7734", "POSTED"),
    Transaction("TXN1006", "CUST002", "Metro Mart", 1250.00, "INR", "2026-11-20", "1190", "POSTED"),
    Transaction("TXN1007", "CUST001", "RideNow", 315.00, "INR", "2026-11-25", "4821", "PENDING"),
    Transaction("TXN1008", "CUST001", "Book Corner", 640.00, "INR", "2026-11-26", "7734", "POSTED"),
]

class MockBankingService:
    """In-memory mock service. No real bank, card network, or payment is contacted."""
    def __init__(self):
        self.cases = {}

    def find_transactions(self, customer_id: str, transaction_id: Optional[str] = None,
                          merchant: Optional[str] = None, amount: Optional[float] = None,
                          date: Optional[str] = None, card_last4: Optional[str] = None) -> List[Transaction]:
        matches = []
        for txn in TRANSACTIONS:
            if txn.customer_id != customer_id:
                continue
            if transaction_id and txn.transaction_id.lower() != transaction_id.lower():
                continue
            if merchant and merchant.lower() not in txn.merchant.lower():
                continue
            if amount is not None and abs(txn.amount - amount) > 0.009:
                continue
            if date and txn.date != date:
                continue
            if card_last4 and txn.card_last4 != card_last4:
                continue
            matches.append(txn)
        return matches

    def create_dispute(self, customer_id: str, transaction: Transaction, reason: str,
                       reason_description: Optional[str] = None):
        if transaction.customer_id != customer_id:
            return {"success": False, "error": "TRANSACTION_NOT_OWNED"}
        if transaction.status != "POSTED":
            return {"success": False, "error": "TRANSACTION_NOT_POSTED"}
        case_id = "DSP-" + uuid.uuid4().hex[:8].upper()
        case = {
            "case_id": case_id,
            "customer_id": customer_id,
            "transaction_id": transaction.transaction_id,
            "merchant": transaction.merchant,
            "amount": transaction.amount,
            "currency": transaction.currency,
            "reason": reason,
            "reason_description": reason_description,
            "status": "SUBMITTED"
        }
        self.cases[case_id] = case
        return {"success": True, "case": case}
