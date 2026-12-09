"""Transaction lookup, filtering, display, and selection for the dispute assistant."""
from datetime import date
import re

from .data import TRANSACTIONS


class TransactionHandler:
    """Own transaction identification and selection during a conversation."""

    def __init__(self, customer_id, service):
        self.customer_id = customer_id
        self.service = service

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
        amount = re.search(r"(?:₹|INR|Rs\.?\s*)\s*([\d,]+(?:\.\d{1,2})?)", text, re.I)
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

    def _search(self, text, state):
        try:
            filters = self._extract_filters(text)
        except ValueError as exc:
            return str(exc) + " Please correct the date or amount and try again."
        if not filters:
            return ("Please provide at least one searchable detail: transaction ID (for example TXN1001), "
                    "known merchant, amount (INR/₹), date (YYYY-MM-DD), or card's last four digits.")
        state["search_filters"] = filters
        try:
            matches = self.service.find_transactions(self.customer_id, **filters)
        except Exception as exc:
            return f"The transaction lookup service is temporarily unavailable ({type(exc).__name__}). Please try again."
        if not matches:
            return ("I could not find a matching transaction in this synthetic account. "
                    "Please check the supplied details; you can correct them and search again. No dispute was created.")
        state["candidates"] = matches
        if len(matches) > 1:
            state["stage"] = "choose"
            lines = ["I found more than one matching transaction. Which one do you want to dispute?"]
            lines.extend(self._transaction_summary(t, i) for i, t in enumerate(matches, 1))
            lines.append("Reply with the list number or exact transaction ID. You can also provide more details to narrow the list.")
            return "\n".join(lines)
        state["selected_transaction"] = matches[0]
        state["stage"] = "reason"
        return ("I found this transaction:\n" + self._transaction_summary(matches[0]) +
                "\nWhat is the reason for disputing it?")

    def _choose(self, text, state):
        candidates = state["candidates"]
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
                    state["candidates"] = refined
                    return "That still matches multiple transactions. Please give the transaction ID or list number."
        if selected is None:
            return "I couldn't identify that choice. Please enter a valid list number or one of the transaction IDs shown, or add a detail to narrow the choices."
        state["selected_transaction"] = selected
        state["candidates"] = []
        state["stage"] = "reason"
        return "Selected:\n" + self._transaction_summary(selected) + "\nWhat is the reason for disputing it?"