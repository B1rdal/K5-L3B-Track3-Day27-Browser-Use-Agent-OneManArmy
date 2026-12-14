"""Shared vocabulary for verified cashier data."""
from typing import Any, Mapping

PAYMENT_KEYS = {
    "artifact_stamp": ("selected_stamp", "artifact_stamp", "stamp"),
    "receiver": ("wallet_receiver", "receiver"),
    "amount": ("deposit_amount", "amount"),
}


def payment_fact(memory: Mapping[str, Any], field: str) -> str:
    facts = memory.get("verified_facts") or {}
    for key in PAYMENT_KEYS[field]:
        fact = facts.get(key)
        if isinstance(fact, Mapping) and fact.get("status") in ("verified", "verified_active"):
            value = fact.get("value")
            if value is not None:
                return str(value)
    return ""
