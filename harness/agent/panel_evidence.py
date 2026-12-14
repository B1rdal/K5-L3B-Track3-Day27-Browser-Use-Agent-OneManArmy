"""Read evidence from an open close-up on the visible page."""
import re
from typing import Any, Mapping


CLOSE_PANEL = r"^(?:cất lại|đóng(?: lại)?|gập lại)\s*:\s*"


def panel_text(snapshot: Mapping[str, Any]) -> str:
    text = str(snapshot.get("text") or "")
    visible_close = r"(?im)^[ \t]*(?:[×✕✖]\s*)?(?:cất lại|đóng lại|gập lại)[ \t]*$"
    return re.split(visible_close, text, maxsplit=1)[-1].strip()
