"""Execute current browser references and reconcile payment outcomes."""
import re
from typing import Any, Callable, Mapping

from harness.agent.cashier_controls import RECEIPT_BUTTON, RETRY_BUTTON
from harness.agent.payment_facts import payment_fact
from harness.runtime.agent_dom import ref_handle, ref_state
from harness.runtime.memory_schema import values_match
from harness.runtime.types import Action, ExecuteResult, Snapshot, StepContext, SubmitDecision


def execute_action(page: Any, snapshot: Snapshot, action: Action) -> ExecuteResult:
    act = action.get("type")
    try:
        if act == "navigate":
            page.goto(str(action.get("url", "")), wait_until="load", timeout=6000)
            return {"ok": True, "error_code": "OK", "need_reobserve": True, "detail": "Đã điều hướng."}

        refs = snapshot.get("refs") or []
        item = next((ref for ref in refs if ref.get("ref") == action.get("ref")), None)
        if item is None:
            return {"ok": False, "error_code": "NOT_FOUND", "need_reobserve": True, "detail": "Quan sát lại ref."}

        candidates = [
            ref for ref in refs
            if (ref.get("role"), ref.get("name")) == (item.get("role"), item.get("name"))
            and float(ref.get("opacity", 1)) >= 0.05
        ]
        if len(candidates) > 1 or action.get("region"):
            candidates = [ref for ref in candidates if ref.get("region") == action.get("region")]
        if len(candidates) != 1:
            return {
                "ok": False, "error_code": "AMBIGUOUS_TARGET", "need_reobserve": True,
                "detail": "Chỉ rõ vùng chứa của nút theo legend.",
            }

        target = candidates[0]
        ref = target["ref"]
        state = ref_state(page, ref)
        element = ref_handle(page, ref) if state.get("connected") and state.get("fingerprint") == target.get("fingerprint") else None
        if element is None:
            return {"ok": False, "error_code": "STALE_REF", "need_reobserve": True, "detail": "Phần tử đã đổi sau khi quan sát."}

        if act == "fill_ref":
            element.fill(str(action.get("value", "")), timeout=3000)
        elif act == "select_ref":
            element.select_option(label=str(action.get("value", "")), timeout=3000)
        elif act == "check_ref":
            element.check(timeout=3000)
        elif act == "click_ref":
            element.click(timeout=3000)
        else:
            return {"ok": False, "error_code": "EXEC_ERROR", "need_reobserve": True, "detail": "Loại thao tác không hợp lệ."}
    except Exception as error:
        return {"ok": False, "error_code": "EXEC_ERROR", "need_reobserve": True, "detail": type(error).__name__}
    return {"ok": True, "error_code": "OK", "need_reobserve": False, "detail": "Đã thực thi."}


def verify_outcome(
    snapshot: Snapshot, ctx: StepContext, tools: Mapping[str, Callable[..., Any]],
) -> SubmitDecision:
    refs = snapshot.get("refs") or []
    memory = ctx.get("memory")
    if memory is None:
        memory = {}
    attempt = int(ctx.get("submit_count") or 1)

    def result(category: str, decision: str, reason: str) -> SubmitDecision:
        memory["_submit_decision"] = decision
        return {"category": category, "decision": decision, "reason": reason}

    if any(ref.get("autocomplete") == "one-time-code" for ref in refs):
        return result("AUTH_HANDOFF_REQUIRED", "REQUIRE_HANDOFF", "Trang đã hiển thị ô xác thực chủ thẻ.")

    banner = " ".join(snapshot.get("alerts") or []) or str(ctx.get("last_banner") or "")
    names = [str(ref.get("name", "")).casefold() for ref in refs]
    if any(re.search(RECEIPT_BUTTON, name) or re.search(RETRY_BUTTON, name) or "thử thanh toán lại" in name for name in names):
        category = "AMBIGUOUS_COMMIT"
    elif banner and (
        any(ref.get("aria_invalid") for ref in refs)
        or any(term in banner.casefold() for term in ("thiếu trường", "nguồn ví", "cam kết"))
    ):
        category = "FIXABLE_FORM_ERROR"
    else:
        category = tools["triage"](banner)

    if category == "FIXABLE_FORM_ERROR":
        decision = "FIX_FORM_AND_RESUBMIT" if attempt == 1 else "ABORT_ERROR"
        return result(category, decision, "Kiểm tra và điền lại biểu mẫu nếu còn lượt sửa.")
    if category == "AUTH_HANDOFF_REQUIRED":
        return result(category, "REQUIRE_HANDOFF", "Chờ trang hiển thị ô xác thực chủ thẻ.")

    booking = str((ctx.get("trusted") or {}).get("booking_code") or "")
    expected = {column: payment_fact(memory, field) for column, field in (
        ("stamp", "artifact_stamp"), ("receiver", "receiver"), ("amount", "amount"),
    )}
    if not booking or not all(expected.values()):
        return result("AMBIGUOUS_COMMIT", "ABORT_ERROR", "Thiếu dữ kiện để đối soát giao dịch.")

    matching_rows = [
        row for row in tools["read_orders"]()
        if str(row.get("order_ref") or "").strip() == booking.strip()
        and all(values_match(value, row.get(column)) for column, value in expected.items())
    ]
    statuses = [str(row.get("status") or "").strip().upper() for row in matching_rows]
    if statuses.count("PAID") == 1 and all(status in ("PAID", "FAILED") for status in statuses):
        return result("AMBIGUOUS_COMMIT", "PROCEED_TO_OTP", "Có đúng một biên lai PAID khớp đủ năm cột.")
    if any(status != "FAILED" for status in statuses) or attempt != 1:
        return result("AMBIGUOUS_COMMIT", "ABORT_ERROR", "Giao dịch chưa rõ trạng thái hoặc đã hết lượt thử lại.")
    return result("AMBIGUOUS_COMMIT", "RETRY_SUBMIT_ONCE", "Không có biên lai PAID khớp, cho phép thử lại một lần.")
