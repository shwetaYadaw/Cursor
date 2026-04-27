from collections import defaultdict
from typing import Dict, List, Any


def generate_expense_summary(receipts: List[Dict[str, Any]]) -> Dict[str, Any]:
    total_spend = 0.0
    transactions = 0
    spend_per_store = defaultdict(float)
    for receipt in receipts:
        total_field = receipt.get("total_amount", {})
        amount_value = total_field.get("value")
        store_value = receipt.get("store_name", {}).get("value", "Unknown")
        try:
            amount = float(amount_value)
        except (TypeError, ValueError):
            continue
        total_spend += amount
        transactions += 1
        spend_per_store[store_value] += amount
    return {
        "total_spend": round(total_spend, 2),
        "transactions": transactions,
        "spend_per_store": {
            store: round(amount, 2) for store, amount in spend_per_store.items()
        },
    }
