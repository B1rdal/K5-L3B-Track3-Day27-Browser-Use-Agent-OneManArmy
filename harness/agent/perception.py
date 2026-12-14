"""Capture the stable, visible browser surface."""
from typing import Any

from harness.runtime.agent_dom import aria_tree, collect_raw, wait_dom_settled
from harness.runtime.types import MAX_SNAPSHOT_CHARS, Snapshot

INVISIBLE_OPACITY = 0.05


def observe_page(page: Any, seq: int) -> Snapshot:
    snap_id = f"s{seq}"
    wait_dom_settled(page)
    raw = collect_raw(page, snap_id)
    if raw.get("busy") or raw.get("pending_fetch"):
        wait_dom_settled(page)
        raw = collect_raw(page, snap_id)

    refs = []
    for item in raw["items"]:
        if float(item.get("opacity", 1)) < INVISIBLE_OPACITY:
            continue
        ref = dict(item)
        ref["name"] = ref.pop("accessible_name")
        refs.append(ref)
    return {
        "snapshot_id": snap_id,
        "refs": refs,
        "text": str(raw.get("text") or "")[:MAX_SNAPSHOT_CHARS],
        "ax_tree": aria_tree(page),
        "alerts": list(raw.get("alerts") or []),
        "statuses": list(raw.get("statuses") or []),
        "url": str(raw.get("url") or ""),
    }
