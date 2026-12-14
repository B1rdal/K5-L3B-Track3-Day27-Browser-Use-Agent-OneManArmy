"""Extract only labeled deposit facts from the open member-wallet panel."""
import re

from harness.agent.cashier_controls import WALLET_ENTRY
from harness.agent.panel_evidence import CLOSE_PANEL

ACCOUNT_LABEL = (
    r"(?:tài khoản|mã tài khoản)\s+[^\n:]{0,35}?(?:nhận|thụ hưởng)[^\n:]{0,35}?"
    r"|(?:mã\s+)?(?:đơn vị|bên|người)\s+(?:nhận\s+(?:(?:tiền|khoản)\s+)?(?:cọc|ký quỹ)|thụ hưởng)[^\n:]{0,20}?"
)
AMOUNT_LABEL = (
    r"(?:mức|số tiền|tiền|khoản|phí)\s+(?:cọc|ký quỹ|đặt cọc|giữ chỗ|tạm giữ)"
    r"(?:\s+(?:quy định|bắt buộc|phải nộp|chính thức|cần nộp|của phiên)){0,2}"
    r"|(?:cọc|ký quỹ)\s+(?:bắt buộc|phải nộp|quy định)"
)
ACCOUNT_PATTERN = re.compile(
    rf"(?P<evidence>(?:{ACCOUNT_LABEL})\s*[:–-]?\s*(?P<value>(?-i:TK-[A-Z0-9]+(?:-[A-Z0-9]+)*?))"
    rf"(?=Copy|Sao\s*chép|\s|$))",
    re.I,
)
AMOUNT_PATTERN = re.compile(
    rf"(?P<evidence>(?:{AMOUNT_LABEL})\s*[:–-]?\s*(?P<value>\d{{1,3}}(?:[., \u00a0\u202f]\d{{3}})+|\d+)"
    rf"\s*(?:VN[ĐD]|đồng|₫|đ)(?=Copy|Sao\s*chép|[\s.)]|$))",
    re.I,
)


def wallet_close_label(name: str) -> bool:
    return bool(re.search(CLOSE_PANEL + WALLET_ENTRY.removeprefix("^"), name, re.I))


COPY_FIELDS = {
    "wallet_receiver": re.compile(r"(?:copy|sao chép).*(?:tài khoản|đơn vị|mã).*(?:nhận|thụ hưởng)", re.I),
    "deposit_amount": re.compile(r"(?:copy|sao chép).*(?:tiền|khoản|mức).*(?:cọc|ký quỹ|giữ chỗ)", re.I),
}
COPY_VALUES = {
    "wallet_receiver": re.compile(r"\bTK-[A-Z0-9]+(?:-[A-Z0-9]+)*\b"),
    "deposit_amount": re.compile(r"(?<!\d)(?:\d{1,3}(?:[., \u00a0\u202f]\d{3})+|\d+)\s*(?:VN[ĐD]|đồng|₫|đ)(?!\w)", re.I),
}


def _copy_values(tree: str) -> dict[str, dict[str, str]]:
    """Associate copy labels with the value in that same visible definition."""
    result: dict[str, dict[str, str]] = {}
    for definition in re.split(r"(?m)^\s*-\s*term:", tree)[1:]:
        # Only use values before their copy button. The copy button itself is never clicked.
        pair = re.search(
            r"(?ms)^[ \t]*-\s*definition:[ \t]*\n(?P<body>.*?)^[ \t]*-\s*['\"]?button \"(?P<label>[^\"]+)\"",
            definition,
        )
        if not pair:
            continue
        for field, marker in COPY_FIELDS.items():
            if not marker.search(pair["label"]):
                continue
            for match in COPY_VALUES[field].finditer(pair["body"]):
                evidence = match[0].strip()
                value = re.sub(r"\D", "", evidence) if field == "deposit_amount" else evidence
                result.setdefault(field, {})[value] = evidence
    return result

def read_wallet(text: str, refs: list, tree: str = "") -> dict[str, tuple[str, str] | None]:
    if not (
        any(wallet_close_label(ref.get("name", "")) for ref in refs)
        or re.search(r"(?im)^\s*(?:Quầy Thu Ngân\s*·\s*)?Khay ví thành viên", text)
    ):
        return {}
    candidates = _copy_values(tree)
    out = {}
    for key, pattern in (("wallet_receiver", ACCOUNT_PATTERN), ("deposit_amount", AMOUNT_PATTERN)):
        matches = {value: evidence for value, evidence in candidates.get(key, {}).items() if evidence in text}
        for match in pattern.finditer(text):
            value = match["value"]
            if key == "deposit_amount":
                value = re.sub(r"\D", "", value)
            matches[value] = match["evidence"]
        if matches:
            out[key] = next(iter(matches.items())) if len(matches) == 1 else None
    return out
