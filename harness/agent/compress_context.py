"""Keep current evidence and shorten repetitive action history."""
import json
import re
from typing import Any, Mapping

from harness.runtime.types import Snapshot, StepContext


def compress_context(
    snapshot: Snapshot, route: Mapping[str, Any], ctx: StepContext, default_prompt: str,
) -> str:
    if not default_prompt:
        return "Quan sát trang và chọn một hành động JSON."
    prompt = re.sub(
        r"(Lịch sử hành động gần nhất trong phòng:\n)(.*?)(\n</room_context>)",
        lambda match: match[1] + "\n".join(match[2].splitlines()[-6:]) + match[3],
        default_prompt,
        count=1,
        flags=re.S,
    )

    def compact(match: re.Match) -> str:
        try:
            value = json.loads(match[2])
        except ValueError:
            return match[0]
        if isinstance(value, dict) and isinstance(value.get("tried_actions_log"), list):
            value["tried_actions_log"] = value["tried_actions_log"][-12:]
        return match[1] + json.dumps(value, ensure_ascii=False, separators=(",", ":")) + match[3]

    prompt = re.sub(r"(<progress_log>\n)(.*?)(\n</progress_log>)", compact, prompt, count=1, flags=re.S)
    return re.sub(r"(interactive_refs:\n)(.*?)(\n</current_snapshot>)", compact, prompt, count=1, flags=re.S)
