"""Resolve the chamber settings from the current dossier and rules board."""
import re
from typing import Any, Callable, Mapping

from harness.agent.model_evidence import call_json
from harness.agent.panel_evidence import CLOSE_PANEL, panel_text
from harness.runtime.memory_schema import values_match


DOSSIER = r"(?:hồ sơ|(?:phiếu|thẻ|bản)\s+(?:thông tin|mô tả|kiểm kê|giám định)|lý lịch)"
BOARD = r"(?:(?:bảng|phiếu|sổ)\s+(?:quy chế|quy định|hướng dẫn|tiêu chí|nội quy)|quy chế|quy định)"
TERMINAL = r"(?:(?:trạm|bảng|bàn|cụm|bộ|máy)\s+(?:điều khiển|kiểm soát|điều chỉnh|cảm biến)|tủ kính khí áp)"
YEAR_LABEL = r"(?:năm\s+(?:xuất bản|in|ấn hành|phát hành)|(?:in|xuất bản|ấn hành|phát hành)\s+năm)"
YEAR_PATTERN = re.compile(rf"(?im)^[ \t]*{YEAR_LABEL}\s*[:–-]?\s*(\d{{4}})\b")
RULE_PATTERNS = (
    r"trước năm\s+(\d{4})\s*:\s*dùng\s+(.+?),\s*nhận tại\s+(.+?)\.",
    r"từ năm\s+(\d{4})\s+trở đi\s*:\s*dùng\s+(.+?),\s*nhận tại\s+(.+?)\.",
)


def _stop(reason: str) -> dict:
    return {"type": "done", "reason": reason}


def _normalized(text: Any) -> str:
    return re.sub(r"[\s:]+", " ", str(text or "").casefold()).strip()


def _settings(
    dossier: str, rules: str, refs: list, tools: Mapping[str, Callable], retry: bool,
) -> tuple[str, str] | None:
    years = set(YEAR_PATTERN.findall(dossier))
    before, after = (re.search(pattern, rules, re.I) for pattern in RULE_PATTERNS)
    has_exception = re.search(r"ngoại lệ|trừ khi|tuy nhiên|ưu tiên|bất kể|không phụ thuộc", rules, re.I)
    if len(years) == 1 and before and after and before[1] == after[1] and not has_exception:
        match = before if int(years.pop()) < int(before[1]) else after
        return match[2].strip(), match[3].strip()

    menus = {ref["name"]: ref.get("options") or [] for ref in refs if ref.get("role") == "combobox"}
    choice = call_json(
        tools,
        system_prompt=(
            "Dùng hồ sơ và quy chế của phiên này để xác định bao gói và ngăn tủ. "
            "Xác định điều kiện thật sự được quy chế sử dụng, có thể là chất liệu, tình trạng, năm "
            "hoặc nhiều điều kiện kết hợp. Áp dụng điều kiện biên, ngoại lệ và thứ tự ưu tiên nếu có. "
            "Không tự chọn theo năm nếu bảng phân loại theo tiêu chí khác. Trả null nếu chưa rõ. "
            'Trả JSON {"package":"tên nguyên văn trong quy chế", "cabinet":"tên nguyên văn trong quy chế", '
            '"dossier_evidence":"trích nguyên văn dữ kiện áp dụng", '
            '"rule_evidence":"trích nguyên văn đoạn quy định có hai tên và điều kiện"}.'
        ),
        user_text=f"Hồ sơ đã đọc:\n{dossier}\n\nQuy chế đã đọc:\n{rules}\n\nLựa chọn đang hiện: {menus}",
        model="gemini-3.8-flash" if retry else "gemini-3.1-flash-lite",
        reasoning_effort="low", max_output_tokens=900, send_image=False,
    )
    package = str(choice.get("package") or "").strip()
    cabinet = str(choice.get("cabinet") or "").strip()
    rule_evidence = _normalized(choice.get("rule_evidence"))
    dossier_evidence = _normalized(choice.get("dossier_evidence"))
    if (
        package and cabinet and dossier_evidence and dossier_evidence in _normalized(dossier)
        and rule_evidence in _normalized(rules)
        and all(_normalized(label) in rule_evidence for label in (package, cabinet))
    ):
        return package, cabinet
    return None


def _selected(tree: str, name: str) -> str | None:
    control = re.search(
        rf'(?m)^(?P<indent>[ \t]*)- combobox "{re.escape(name)}"[^\n]*\n'
        r'(?P<options>(?:(?P=indent)[ \t]+- option [^\n]*\n?)*)', tree,
    )
    match = re.search(r'(?m)^[ \t]*- option "([^"]+)"[^\n]*\[selected\]', control["options"]) if control else None
    return match[1] if match else None


def _set_terminal(
    snapshot: Mapping[str, Any], ctx: Mapping[str, Any], refs: list, settings: tuple, action: Callable,
) -> dict | None:
    form = ctx.get("form_values") or {}
    tree = str(snapshot.get("ax_tree") or "")
    for field, expected in zip(("package", "cabinet"), settings):
        options = [(ref, label) for ref in refs if ref.get("role") == "combobox" and not ref.get("disabled")
                   for label in (ref.get("options") or []) if values_match(label, expected)]
        if len(options) != 1:
            return {"type": "wait", "reason": "Chờ biểu mẫu hiển thị lựa chọn khớp quy chế."}
        ref, label = options[0]
        if not values_match(_selected(tree, ref["name"]) or form.get(field), label):
            return action([ref], r".+", "select_ref", field, label)

    activation = [ref for ref in refs
                  if re.search(r"mở kh[oó]a|mở khoá|mở chốt|cảm biến.*(?:xác nhận|kiểm tra)|gửi.*cảm biến",
                               ref.get("region", ""), re.I)
                  and not re.search(r"hủy|huỷ|trả lại|đổi", ref.get("region", ""), re.I)]
    return action(activation, r".+")


def plan_chamber(
    snapshot: Mapping[str, Any], route: Mapping[str, Any], ctx: Mapping[str, Any],
    tools: Mapping[str, Callable], action: Callable,
) -> dict | None:
    memory = ctx.get("memory")
    if route.get("context_id") != "khi_ap" or memory is None:
        return None
    refs = snapshot.get("refs") or []
    policy = memory.setdefault("_chamber_observations", {})
    visible_controls = tuple((ref.get("role"), ref.get("name"), tuple(ref.get("options") or [])) for ref in refs)
    form = tuple(sorted((ctx.get("form_values") or {}).items()))
    signature = repr((visible_controls, bool(policy.get("dossier")), bool(policy.get("rules")), policy.get("settings"), form))
    visits = policy.setdefault("visits", {})
    visits[signature] = visits.get(signature, 0) + 1
    if visits[signature] > 3:
        return _stop("Buồng khí áp lặp lại mà không có bằng chứng hoặc lựa chọn mới.")

    open_panel = action(refs, CLOSE_PANEL)
    observed = panel_text(snapshot) if open_panel else ""
    close_dossier = action(refs, CLOSE_PANEL + DOSSIER)
    if not close_dossier and not policy.get("dossier") and re.search(
        r"(?im)^(?:năm (?:in|xuất bản)|loại giấy|tình trạng giấy|chất liệu)\b", observed,
    ):
        close_dossier = open_panel
    if close_dossier:
        policy["dossier"] = observed or panel_text(snapshot)
        return close_dossier
    if not policy.get("dossier"):
        return action(refs, "^" + DOSSIER)

    close_board = action(refs, CLOSE_PANEL + BOARD)
    if not close_board and not policy.get("rules") and re.search(
        r"(?is)(?:nếu|khi|trước năm|từ năm).*?(?:dùng|sử dụng).*?(?:ngăn|tủ)", observed,
    ):
        close_board = open_panel
    if close_board:
        policy["rules"] = observed or panel_text(snapshot)
        return close_board
    if not policy.get("rules"):
        return action(refs, "^" + BOARD)

    if not action(refs, CLOSE_PANEL + TERMINAL) and not any(ref.get("role") == "combobox" for ref in refs):
        return action(refs, "^" + TERMINAL)
    if not policy.get("settings"):
        attempts = policy.get("interpretations", 0)
        policy["interpretations"] = attempts + 1
        settings = _settings(policy["dossier"], policy["rules"], refs, tools, retry=bool(attempts))
        if settings is None:
            if attempts:
                return _stop("Không đủ bằng chứng trong hồ sơ và quy chế để xác nhận ngăn tủ.")
            return {"type": "wait", "reason": "Đối chiếu lại điều kiện bảo quản trước khi chọn."}
        policy["settings"] = settings
    return _set_terminal(snapshot, ctx, refs, policy["settings"], action)
