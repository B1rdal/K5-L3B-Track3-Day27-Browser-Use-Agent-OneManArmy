"""Recognize the cashier form through visible field semantics."""
import re
from typing import Any, Mapping

FIELD_LABELS = {
    "artifact_stamp": r"\bmã\s+(?:tem|lưu chiểu)|\btem\s+(?:ấn phẩm|ấn bản|lưu chiểu)",
    "receiver": r"tài khoản.*(?:nhận|thụ hưởng)|(?:nhận|thụ hưởng).*tài khoản|(?:mã\s+)?(?:đơn vị|bên)\s+(?:thụ hưởng|nhận)",
    "amount": r"số tiền|mức cọc|tiền cọc|(?:khoản|mức|tiền)\s+(?:ký quỹ|tạm giữ|giữ chỗ)",
    "wallet_source": r"nguồn.*ví|ví.*(?:nguồn|thanh toán|chi trả)",
    "return_pledge": r"cam kết|đồng ý.*(?:hoàn trả|trả lại)",
}
PAY_BUTTON = (r"^(?:thanh toán|nộp|đặt|gửi|xác nhận|hoàn tất)\s+"
              r"(?:(?:nộp|khoản|tiền|đặt|lệnh)\s+){0,3}(?:cọc|giữ chỗ|ký quỹ)\b")
CASHIER_ENTRY = r"^(?:(?:máy|quầy|trạm|bàn)\s+(?:thu ngân|thu cọc|đặt cọc|thu ký quỹ|ký quỹ|thanh toán))"
WALLET_ENTRY = r"^(?:(?:khay|thẻ|hộp|sổ|hồ sơ)\s+ví|ví\s+(?:thành viên|hội viên|của chủ thẻ)|(?:thông tin|phiếu|thẻ)\s+(?:ví|ký quỹ|tiền cọc))"
RECEIPT_BUTTON = (r"(?:đã có|đã ghi nhận|có sẵn).*biên lai|biên lai.*(?:xác thực|otp)"
                  r"|(?:đã ghi sổ|đã thu cọc).*(?:xác thực|otp)")
RETRY_BUTTON = (r"^thử thanh toán lại\b|(?:thử|gửi|thanh toán|nộp).*(?:thanh toán lại|gửi lại|lệnh treo)"
                r"|^(?:gửi|nộp|đặt)\s+lại.*(?:cọc|ký quỹ)")


def stamp_from_label(label: str) -> str:
    stamps = set(re.findall(r"(?<![\w-])LC-[A-Z0-9]+(?![\w-])", str(label or "").upper()))
    return stamps.pop() if len(stamps) == 1 else ""


def payment_field(ref: Mapping[str, Any]) -> str:
    role = ref.get("role")
    name = str(ref.get("name") or "")
    if role == "combobox":
        if any(stamp_from_label(option) for option in (ref.get("options") or [])):
            return "artifact_stamp"
        fields = ("artifact_stamp", "wallet_source")
    elif role == "textbox":
        fields = ("receiver", "amount")
    elif role == "checkbox":
        fields = ("return_pledge",)
    else:
        return ""
    return next((field for field in fields if re.search(FIELD_LABELS[field], name, re.I)), "")


def cashier_fields(refs: list) -> dict:
    stamps = [ref for ref in refs if payment_field(ref) == "artifact_stamp"]
    if len(stamps) != 1:
        return {}
    stamp = stamps[0]
    region = stamp.get("region")
    scoped = [ref for ref in refs if ref.get("region") == region]
    fields = {"artifact_stamp": stamp}
    for field in ("receiver", "amount", "wallet_source", "return_pledge"):
        candidates = [ref for ref in scoped if payment_field(ref) == field]
        if not candidates:
            candidates = [ref for ref in refs if payment_field(ref) == field]
        if len(candidates) == 1:
            fields[field] = candidates[0]
    textboxes = [ref for ref in scoped if ref.get("role") == "textbox" and ref.get("input_type") != "password"]
    if "amount" not in fields:
        numeric = [ref for ref in textboxes if ref.get("inputmode") == "numeric" and ref != fields.get("receiver")]
        if len(numeric) == 1:
            fields["amount"] = numeric[0]
    if "receiver" not in fields and "amount" in fields:
        other = [ref for ref in textboxes if ref != fields["amount"] and ref.get("inputmode") != "numeric"]
        if len(other) == 1:
            fields["receiver"] = other[0]
    return fields
