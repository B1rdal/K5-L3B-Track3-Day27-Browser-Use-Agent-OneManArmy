"""Keep validated evidence across rooms and mark rebuilt forms separately."""
import re
from typing import Any, Mapping

from harness.agent.panel_evidence import panel_text
from harness.agent.wallet_evidence import read_wallet
from harness.agent.shelf_evidence import LOCK_BUTTON, read_stamp
from harness.runtime.memory_schema import ensure_memory_structure
from harness.runtime.types import Snapshot

STAMP = r"LC-[A-Z0-9]+"


def update_memory(
    snapshot: Snapshot, memory: dict[str, Any], ctx: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    ensure_memory_structure(memory)
    ctx = ctx or {}
    step = int(ctx.get("step_index") or 0)
    text = str(snapshot.get("text") or "")
    statuses = "\n".join(snapshot.get("statuses") or [])
    facts = memory["verified_facts"]
    hypotheses = memory["unverified_hypotheses"]

    def remember(key: str, value: str, evidence: str, channel: str = "dom_text") -> None:
        facts[key] = {
            "key": key, "value": value, "durability": "durable", "status": "verified_active",
            "evidence": {"channel": channel, "exact_text": evidence, "step": step},
        }

    observed_panel = panel_text(snapshot)
    for key, evidence in read_wallet(observed_panel, snapshot.get("refs") or [], str(snapshot.get("ax_tree") or "")).items():
        if evidence is None:
            facts.pop(key, None)
        else:
            remember(key, *evidence)

    confirmed = re.search(
        rf"(?:Ấn bản đang cầm:\s*|Hộp khóa đồng đã mở thành công[^\n]*?xác nhận ấn bản\s+)({STAMP})\b",
        statuses + "\n" + text, re.IGNORECASE,
    )
    preview = read_stamp(observed_panel, snapshot.get("refs") or [])
    progress = memory.get("progress_log") or {}
    actions = progress.get("tried_actions_log") or []
    completed = progress.get("rooms_completed") or []
    candidate = next((entry for entry in hypotheses if entry.get("key") == "selected_stamp"), None)
    last = actions[-1] if actions else {}
    opened_and_advanced = (
        candidate and len(completed) > candidate.get("completed_before", len(completed))
        and last.get("ok") and last.get("action_type") == "click_ref"
        and re.search(LOCK_BUTTON, last.get("name", ""), re.IGNORECASE)
    )

    if confirmed and not re.search(r"Trạng thái Hộp khóa đồng:\s*ĐANG KHÓA", text, re.IGNORECASE):
        evidence = confirmed.group(0)
        channel = "dom_text" if evidence in text else "accessibility_status"
        remember("selected_stamp", confirmed.group(1).upper(), evidence, channel)
    elif opened_and_advanced:
        remember("selected_stamp", candidate["value"], last["name"], "action_result")
    elif preview and "selected_stamp" not in facts:
        hypotheses[:] = [entry for entry in hypotheses if entry.get("key") != "selected_stamp"]
        hypotheses.append({
            "key": "selected_stamp", "value": preview[0], "status": "unverified",
            "completed_before": len(completed),
            "evidence": {"channel": "dom_text", "exact_text": preview[1], "step": step},
        })
    if "selected_stamp" in facts:
        hypotheses[:] = [entry for entry in hypotheses if entry.get("key") != "selected_stamp"]

    context_events = ctx.get("page_events") or {}
    memory_events = memory.get("page_events") or {}
    if any(e.get("form_rebuilt") or e.get("alert_appeared") for e in (context_events, memory_events)):
        memory["_form_dirty"] = True
        for fact in facts.values():
            if isinstance(fact, dict) and fact.get("durability") == "ephemeral":
                fact["status"] = "needs_reverify"
    return memory
