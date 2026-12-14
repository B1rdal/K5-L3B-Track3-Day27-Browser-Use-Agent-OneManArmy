"""Inspect visible candidates before submitting a shelf combination."""
import json
import re
from typing import Any, Callable, Mapping

from harness.agent.model_evidence import call_json
from harness.agent.panel_evidence import CLOSE_PANEL, panel_text
from harness.agent.shelf_evidence import BOOK_PANEL, LOCK_BUTTON, LOCK_REJECTION, NOTE_ENTRY, NOTE_PANEL, SLOT_PATTERN, read_stamp

DRAWER_ENTRY = r"(?:ngăn.*thẻ|hộc.*thẻ|hộp.*thẻ|khay.*mục lục)"
DRAWER_PANEL = CLOSE_PANEL + r".*" + DRAWER_ENTRY
LOCK_ENTRY = r"(?:hộp|ổ)\s+(?:khóa|khoá)\b"
LOCK_PANEL = CLOSE_PANEL + r".*(?:khóa|khoá|bánh số)"
NOTE_HEADING = r"(?:lấy giúp|nhờ bạn|rút giúp|tìm giúp)[^\n:]*:\s*"
DRAWER_DIGIT = r"(?:ngăn kệ(?: số)?|mã ngăn|chữ số đầu(?: tiên)?(?: của tổ hợp)?|bánh số đầu)\s*[:=–-]?\s*(\d)\b"


def _read_request(text: str, tree: str, note_name: str) -> str:
    title = note_name.partition(":")[2].strip()
    lines = tree.splitlines()
    for index, line in enumerate(lines):
        if line.strip() != f'- region "{title}":':
            continue
        indent = len(line) - len(line.lstrip())
        paragraphs = []
        for child in lines[index + 1:]:
            clean = child.lstrip()
            if clean and len(child) - len(clean) <= indent:
                break
            if clean.startswith("- paragraph: "):
                value = clean.removeprefix("- paragraph: ").strip('" ')
                if value and not value.startswith("—") and not value.endswith(":"):
                    paragraphs.append(value)
        if paragraphs:
            return " ".join(paragraphs)

    request = re.search(NOTE_HEADING + r"(.+?)(?:\n\s*(?:—|Cất lại:)|$)", text, re.I | re.S)
    return " ".join(request[1].split()) if request else ""


def _route_view(ctx: Mapping[str, Any]) -> dict:
    section = re.search(r"<route_and_tools>\s*(.*?)\s*</route_and_tools>", str(ctx.get("compressed_prompt") or ""), re.S)
    if not section:
        return {}
    try:
        result = json.loads(section[1])
    except ValueError:
        return {}
    return result if isinstance(result, dict) else {}


def _review_book(request: str, shelf: dict, retry: bool, tools: Mapping[str, Callable]) -> dict[str, str]:
    prompt = (
        "Kiểm chứng đúng bìa sách lớn đang mở trong cận cảnh. Bỏ qua kệ phía sau. "
        "Đối chiếu riêng màu bìa, biểu tượng, dấu niêm phong và tình trạng nêu trong yêu cầu. "
        "Nhìn dấu gạch hủy, vết rách và màu sáp ở chính cận cảnh. Nhãn vị trí và mã tem không xác định được bìa. "
        "Chỉ trả mismatch khi có chi tiết nhìn thấy mâu thuẫn trực tiếp với yêu cầu. "
        "Nếu một chi tiết bị che hoặc khó thấy, trả unclear và ghi chi tiết nào còn thiếu. "
        "Chỉ trả match khi các đặc điểm được yêu cầu đều có bằng chứng trực quan và không có mâu thuẫn. "
        'Trả JSON {"verdict":"match|mismatch|unclear","evidence":"đặc điểm nhìn thấy và điểm còn thiếu"}.'
    )
    evidence = ""
    if retry:
        observed = shelf.get("reviews") or {}
        evidence = f"\nCác nhận xét trước (có thể sai, hãy kiểm tra lại bằng ảnh hiện tại): {json.dumps(observed, ensure_ascii=False)}"
    parsed = call_json(
        tools,
        system_prompt=prompt, user_text=f"Yêu cầu của thủ thư: {request}{evidence}",
        model="gemini-4-hydrogen" if retry else "gemini-3.8-flash",
        reasoning_effort="medium" if retry else "low", max_output_tokens=1200, send_image=True,
    )
    verdict = str(parsed.get("verdict") or "").strip().casefold()
    evidence = str(parsed.get("evidence") or "").strip()[:300]
    if verdict not in ("match", "mismatch") or not evidence:
        verdict = "unclear"
    return {"verdict": verdict, "evidence": evidence}


def _rank_slots(slots: dict[int, tuple], shelf: dict, tools: Mapping[str, Callable]) -> list[int]:
    layout = ", ".join(f"{slot}: tâm ảnh {xy}" for slot, xy in sorted(slots.items()))
    parsed = call_json(
        tools,
        system_prompt=(
            "Xếp thứ tự những vị trí đáng mở cận cảnh để tìm đúng ấn bản trên kệ. "
            "Đối chiếu yêu cầu về màu, biểu tượng, dấu niêm phong, tình trạng sách. "
            "Ưu tiên vị trí nhiều dấu hiệu phù hợp. Việc mở để đọc không đồng nghĩa đã xác thực. "
            'Chỉ trả JSON {"slots":[<vị trí ưu tiên nhất>, ...]}. Danh sách rỗng nếu ảnh không đủ rõ.'
        ),
        user_text=(
            f"Yêu cầu của thủ thư: {shelf['request']}\nTâm từng ảnh: {layout}. "
            f"Những vị trí đã kiểm tra: {list(shelf.get('reviews', {}))}."
        ),
        model="gemini-3.8-flash", reasoning_effort="none", max_output_tokens=384, send_image=True,
    )
    candidates = parsed.get("slots")
    if not isinstance(candidates, list):
        return []
    return list(dict.fromkeys(slot for slot in candidates if type(slot) is int and slot in slots))


def _forget_book(shelf: dict) -> None:
    for key in ("stamp_digits", "verified_slot", "selected_slot"):
        shelf.pop(key, None)


def _next_book(
    refs: list, shelf: dict, ctx: Mapping[str, Any], tools: Mapping[str, Callable], action: Callable,
) -> dict | None:
    slots = {}
    for ref in refs:
        match = re.search(SLOT_PATTERN, ref.get("name", ""), re.I)
        if ref.get("role") == "img" and match:
            box = ref.get("bbox") or {}
            slots[int(match[1])] = (
                box.get("x", 0) + box.get("width", 0) // 2,
                box.get("y", 0) + box.get("height", 0) // 2,
            )
    buttons = {}
    for slot in slots:
        matching = [ref for ref in refs if ref.get("role") == "button"
                    and (match := re.search(SLOT_PATTERN, ref.get("name", ""), re.I)) and int(match[1]) == slot]
        if move := action(matching, r".+"):
            buttons[slot] = move
    if not buttons:
        return None

    reviews = shelf.setdefault("reviews", {})
    view = _route_view(ctx)
    strict_labels = {
        int(ref["name"][-1]) for ref in refs
        if ref.get("role") == "img" and re.search(r"vị trí \d$", ref["name"], re.I)
    }
    if not reviews and view.get("visual_triage_shelf_available") and strict_labels == set(buttons):
        return {"type": "visual_triage_shelf", "query": shelf["request"], "reason": "Đối chiếu mô tả với hình trên kệ."}

    suggested = re.match(r"SLOT_(\d+)\b", view.get("vision_shelf_result", ""))
    if suggested and int(suggested[1]) in buttons:
        shelf.setdefault("initial_slot", int(suggested[1]))
    initial = shelf.get("initial_slot")
    if not reviews and initial in buttons:
        shelf["selected_slot"] = initial
        return buttons[initial]

    unvisited = {slot: slots[slot] for slot in buttons if str(slot) not in reviews}
    if unvisited:
        if "ranked_slots" not in shelf:
            shelf["ranked_slots"] = _rank_slots(unvisited, shelf, tools)
        order = shelf["ranked_slots"] + sorted(unvisited)
        selected = next(slot for slot in order if slot in unvisited)
        # Opening a visible book gathers evidence, even if the overview could not rank it.
        shelf["selected_slot"] = selected
        return buttons[selected]

    revisited = shelf.setdefault("revisited", [])
    if len(revisited) < 2:
        order = [initial, *shelf.get("ranked_slots", []), *sorted(buttons)]
        for slot in order:
            verdict = reviews.get(str(slot), {}).get("verdict")
            recheck = verdict == "unclear" or (slot == initial and verdict == "mismatch")
            if slot in buttons and recheck and slot not in revisited:
                shelf["selected_slot"] = slot
                shelf["recheck_slot"] = slot
                revisited.append(slot)
                return buttons[slot]
    return {"type": "done", "reason": "Không còn cận cảnh có đủ bằng chứng khớp yêu cầu."}


def _lock_action(snapshot: Mapping[str, Any], refs: list, shelf: dict, action: Callable) -> dict | None:
    unlock = action(refs, LOCK_BUTTON)
    if unlock is None:
        return action(refs, "^" + LOCK_ENTRY)
    if shelf.get("verified_slot") is None or shelf["verified_slot"] != shelf.get("selected_slot"):
        return {"type": "done", "reason": "Chưa xác minh ảnh ấn bản trước khi mở chốt."}
    code = shelf["digit"] + shelf["stamp_digits"]
    feedback = {
        int(index): int(digit)
        for index, digit in re.findall(
            r'(?m)^\s*-\s*status "Bánh số\s+([1-3])":\s*"?([0-9])"?\s*$',
            str(snapshot.get("ax_tree") or ""),
        )
    }
    if set(feedback) != {1, 2, 3}:
        if shelf.get("uses_wheel_feedback"):
            if shelf.get("wheel_read_pending"):
                return {"type": "done", "reason": "Không đọc lại được trạng thái bánh số."}
            shelf["wheel_read_pending"] = True
            return {"type": "wait", "reason": "Chờ đọc lại các bánh số hiện tại."}
        return {"type": "set_lock_wheels", "code": code, "reason": "Đặt tổ hợp đã đọc từ thẻ và tem."}

    shelf.pop("wheel_read_pending", None)
    for index, target in enumerate(code, start=1):
        forward = (int(target) - feedback[index]) % 10
        if forward == 0:
            continue
        direction = "giảm" if forward > 5 else "tăng"
        move = action(refs, rf"^Bánh số {index}:\s*{direction}$")
        if move is None and direction == "giảm":
            move = action(refs, rf"^Bánh số {index}:\s*tăng$")
        if move is not None:
            shelf["uses_wheel_feedback"] = True
        return move
    return unlock


def plan_shelf(
    snapshot: Mapping[str, Any], route: Mapping[str, Any], ctx: Mapping[str, Any],
    llm_tools: Mapping[str, Callable], action: Callable,
) -> dict | None:
    if route.get("context_id") != "muc_luc" or ctx.get("memory") is None:
        return None
    refs = snapshot.get("refs") or []
    text = str(snapshot.get("text") or "")
    shelf = ctx["memory"].setdefault("_shelf_observations", {})
    reviews = shelf.setdefault("reviews", {})
    close_note = action(refs, NOTE_PANEL)
    close_drawer = action(refs, DRAWER_PANEL)
    close_book = action(refs, BOOK_PANEL)
    close_lock = action(refs, LOCK_PANEL)
    if close_note:
        request = _read_request(text, str(snapshot.get("ax_tree") or ""), close_note["name"]) or panel_text(snapshot)
        if request:
            shelf["request"] = request
            return close_note
        return None
    if not shelf.get("request"):
        return action(refs, "^" + NOTE_ENTRY)
    if close_drawer:
        digits = set(re.findall(DRAWER_DIGIT, panel_text(snapshot), re.I))
        if len(digits) == 1:
            shelf["digit"] = digits.pop()
            return close_drawer
        return action(refs, r"^(?:kéo|mở|rút).*(?:ngăn|hộc|khay|thẻ)")
    if not shelf.get("digit"):
        return action(refs, "^" + DRAWER_ENTRY)

    alerts = "\n".join(snapshot.get("alerts") or [])
    actions = (ctx["memory"].get("progress_log") or {}).get("tried_actions_log") or []
    last_action = actions[-1] if actions else {}
    just_tried_lock = re.search(LOCK_BUTTON, last_action.get("name", ""), re.I)
    slot = shelf.get("selected_slot")
    if close_lock and just_tried_lock and re.search(LOCK_REJECTION, alerts + "\n" + text, re.I):
        shelf["rejected_unlocks"] = shelf.get("rejected_unlocks", 0) + 1
        if shelf["rejected_unlocks"] >= 2 or slot is None:
            return {"type": "done", "reason": "Chốt từ chối tổ hợp đã có bằng chứng. Dừng thử lại."}
        reviews[str(slot)] = {"verdict": "lock_rejected", "evidence": "Tổ hợp bị chốt từ chối."}
        _forget_book(shelf)
        return close_lock

    if close_book:
        if slot is None:
            return {"type": "done", "reason": "Không xác định được vị trí của cận cảnh hiện tại."}
        evidence = read_stamp(panel_text(snapshot), refs)
        retry = shelf.pop("recheck_slot", None) == slot
        if evidence:
            if str(slot) not in reviews or retry:
                reviews[str(slot)] = _review_book(shelf["request"], shelf, retry, llm_tools)
            if reviews[str(slot)]["verdict"] == "match":
                shelf["verified_slot"] = slot
                shelf["stamp_digits"] = evidence[0].split("-")[1]
                return close_book
        else:
            reviews[str(slot)] = {"verdict": "unclear", "evidence": "Không đọc được tem trong cận cảnh."}
        _forget_book(shelf)
        return close_book
    if shelf.get("stamp_digits"):
        return _lock_action(snapshot, refs, shelf, action)
    if close_lock:
        return close_lock
    if not route.get("use_visual_decision"):
        return action(refs, r"^(?:Đèn|Bật đèn)")
    return _next_book(refs, shelf, ctx, llm_tools, action)
