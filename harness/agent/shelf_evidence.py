"""Interpret only evidence exposed by the current shelf UI."""
import re

from harness.agent.panel_evidence import CLOSE_PANEL

STAMP_PATTERN = r"LC-[0-9]{2}"
SLOT_PATTERN = r"\b(?:vị trí|ô(?: kệ)?|ngăn kệ)\s*(?:số\s*)?#?\s*(\d+)\s*[.)]?$"
NOTE_ENTRY = r"(?:tờ dặn|phiếu nhắn|lời dặn|thư nhắn|ghi chú.*thủ thư)"
NOTE_PANEL = CLOSE_PANEL + r".*" + NOTE_ENTRY
BOOK_PANEL = CLOSE_PANEL + r".*(?:cận cảnh|ấn bản (?:trên|của) (?:giá|kệ)|vật phẩm trên giá)"
LOCK_BUTTON = r"^(?:mở chốt|thử tổ hợp|xác nhận tổ hợp|mở ổ kh[oó]a|mở ổ khoá)\b"
LOCK_REJECTION = r"chưa bật được chốt|sai tổ hợp|tổ hợp[^.\n]*không (?:đúng|khớp|hợp lệ)|mã[^.\n]*không khớp"


def read_stamp(text: str, refs: list) -> tuple[str, str] | None:
    if not any(re.search(BOOK_PANEL, ref.get("name", ""), re.I) for ref in refs):
        return None
    labeled = list(re.finditer(
        rf"(?:gáy sách in mã tem|mã tem in trên gáy|tem lưu chiểu in trên gáy|dấu lưu chiểu trên gáy|mã trên gáy)"
        rf"(?:\s*[·–-]\s*(?:vị trí|ô)(?:\s+số)?\s*\d+)?"
        rf"\s*:?\s*({STAMP_PATTERN})\b",
        text,
        re.I,
    ))
    if len({match[1].upper() for match in labeled}) == 1:
        return labeled[0][1].upper(), labeled[0][0]
    if labeled:
        return None
    matches = set(re.findall(rf"\b{STAMP_PATTERN}\b", text, re.I))
    if len(matches) != 1:
        return None
    stamp = matches.pop()
    return stamp.upper(), stamp
