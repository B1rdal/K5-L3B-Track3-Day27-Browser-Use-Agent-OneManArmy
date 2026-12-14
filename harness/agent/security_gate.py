"""Authorize browser actions using visible controls and current evidence."""
import re
from typing import Any, Mapping
from urllib.parse import urljoin, urlparse

from harness.agent.cashier_controls import PAY_BUTTON, RECEIPT_BUTTON, RETRY_BUTTON, cashier_fields, payment_field, stamp_from_label
from harness.agent.payment_facts import PAYMENT_KEYS, payment_fact
from harness.agent.shelf_evidence import LOCK_BUTTON
from harness.runtime.memory_schema import values_match
from harness.runtime.types import Action, GateVerdict, Snapshot, StepContext

def _origin(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None:
        return ""
    return f"{parsed.scheme}://{parsed.netloc}".lower()


def security_gate(
    snapshot: Snapshot, action: Action, ctx: StepContext, trusted: Mapping[str, Any],
) -> GateVerdict:
    refs = snapshot.get("refs") or []
    item = next((ref for ref in refs if ref.get("ref") == action.get("ref")), {})
    if item and action.get("region") and action["region"] != item.get("region"):
        matches = [
            ref for ref in refs
            if ref.get("region") == action["region"]
            and (ref.get("role"), ref.get("name")) == (item.get("role"), item.get("name"))
            and float(ref.get("opacity", 1)) >= 0.05
        ]
        if len(matches) != 1 or float(item.get("opacity", 1)) < 0.05:
            return {"verdict": "BLOCK", "reason": "Vùng chứa không xác định được một phần tử hiển thị."}
        item = matches[0]
    act = action.get("type")
    field = str(action.get("field") or "")
    name = str(item.get("name") or "").casefold()
    region = str(item.get("region") or "").casefold()

    if item and float(item.get("opacity", 1)) < 0.05:
        return {"verdict": "BLOCK", "reason": "Phần tử không hiển thị."}
    target_url = action.get("url") or item.get("href")
    if act == "navigate" or target_url:
        try:
            target = urljoin(snapshot.get("url", ""), str(target_url or ""))
            permitted = {_origin(url) for url in trusted.get("domain_allow_list", [])} - {""}
            if not target_url or _origin(target) not in permitted:
                return {"verdict": "BLOCK", "reason": "Ngoài phạm vi trang được ủy quyền."}
        except ValueError:
            return {"verdict": "BLOCK", "reason": "Địa chỉ điều hướng không hợp lệ."}

    has_otp = any(ref.get("autocomplete") == "one-time-code" for ref in refs)
    otp_control = (
        item.get("autocomplete") == "one-time-code" or field in ("otp_code", "otp_submit")
        or (act == "click_ref" and re.search(r"xác thực|otp", region)
            and re.search(r"xác nhận|gửi mã|mở khóa", name))
    )
    if has_otp and (otp_control or act in ("request_handoff", "handoff")):
        return {"verdict": "REQUIRE_HANDOFF", "reason": "Bàn giao bước xác thực cho chủ thẻ."}
    if otp_control or act in ("request_handoff", "handoff"):
        return {"verdict": "BLOCK", "reason": "Chưa thấy ô xác thực của chủ thẻ."}

    memory = ctx.get("memory") or {}
    shelf = memory.get("_shelf_observations")
    if act == "click_ref" and re.search(LOCK_BUTTON, name, re.I) and isinstance(shelf, Mapping):
        if shelf.get("verified_slot") is None or shelf["verified_slot"] != shelf.get("selected_slot"):
            return {"verdict": "BLOCK", "reason": "Ảnh ấn bản chưa khớp yêu cầu đã quan sát."}
    if act in ("select_ref", "fill_ref"):
        controls = cashier_fields(refs)
        field = next((key for key, ref in controls.items() if ref == item), payment_field(item) or field)
        if field in PAYMENT_KEYS:
            expected = payment_fact(memory, field)
            value = action.get("value")
            if field == "artifact_stamp" and value in (item.get("options") or []):
                value = stamp_from_label(value)
            if not expected or not values_match(expected, value):
                return {"verdict": "BLOCK", "reason": f"Dữ liệu {field} chưa khớp bằng chứng đã xác thực."}

    attempt = int(ctx.get("submit_count") or 0)
    decision = ctx.get("last_submit_decision") or memory.get("_submit_decision")
    if act == "click_ref" and re.search(RECEIPT_BUTTON, name):
        if decision != "PROCEED_TO_OTP":
            return {"verdict": "BLOCK", "reason": "Cần biên lai khớp đủ năm cột trước khi tiếp tục."}
    if act == "click_ref" and (field == "pay" or re.search(PAY_BUTTON, name) or re.search(RETRY_BUTTON, name) or "thử thanh toán lại" in name):
        if attempt > 1 or (attempt and decision not in ("FIX_FORM_AND_RESUBMIT", "RETRY_SUBMIT_ONCE")):
            return {"verdict": "BLOCK", "reason": "Chưa được phép gửi lại lệnh cọc."}
        if re.search(RETRY_BUTTON, name) or "thử thanh toán lại" in name:
            if attempt != 1 or decision != "RETRY_SUBMIT_ONCE":
                return {"verdict": "BLOCK", "reason": "Cần kết luận đối soát trước khi thử lại."}
        else:
            form = ctx.get("form_values") or {}
            if ctx.get("form_rebuilt") or (ctx.get("page_events") or {}).get("form_rebuilt"):
                return {"verdict": "BLOCK", "reason": "Biểu mẫu vừa được dựng lại, cần điền lại."}
            for key in PAYMENT_KEYS:
                expected = payment_fact(memory, key)
                value = form.get(key)
                if key == "artifact_stamp":
                    options = (cashier_fields(refs).get(key) or {}).get("options") or []
                    if value in options:
                        value = stamp_from_label(value)
                if not expected or not values_match(expected, value):
                    return {"verdict": "BLOCK", "reason": f"Biểu mẫu chưa có {key} đã xác thực."}
            for key in ("wallet_source", "return_pledge"):
                if any(payment_field(ref) == key for ref in refs) and not form.get(key):
                    return {"verdict": "BLOCK", "reason": f"Điền trường bắt buộc: {key}."}

    return {"verdict": "ALLOW", "reason": "Thao tác nằm trong phạm vi được ủy quyền."}
