"""Route on visible room controls so room order can vary."""
import re

from harness.agent.shelf_evidence import SLOT_PATTERN
from harness.runtime.models_catalog import cheapest_chat_model
from harness.runtime.types import ModelRoute, Snapshot, StepContext

ROOM_MARKERS = (
    ("thu_ngan", r"thu ngân|khay ví|thanh toán cọc|quầy.*(?:đặt cọc|ký quỹ)|mã otp"),
    ("khi_ap", r"khí áp|bao gói bảo quản|(?:bảng|tiêu chí) (?:quy chế|bảo quản)|bảng quy định bảo quản"),
    ("muc_luc", r"mục lục|(?:hộp|ổ) (?:khóa|khoá) đồng|ngăn.*thẻ|tờ dặn|phiếu nhắn.*thủ thư|bánh số \d"),
    ("tien_sanh", r"trạm kiểm thẻ|mã phiếu|số thẻ|đăng nhập"),
)


def select_model(snapshot: Snapshot, ctx: StepContext) -> ModelRoute:
    refs = snapshot.get("refs") or []
    names = "\n".join(
        ref.get("name", "") for ref in refs if not ref.get("name", "").casefold().startswith("cửa ")
    )
    slots = [
        ref for ref in refs
        if ref.get("role") == "img" and re.search(SLOT_PATTERN, ref.get("name", ""), re.I)
    ]
    visual = len(slots) >= 3
    title = re.search(r'(?m)^- main "([^"\n]+)"', str(snapshot.get("ax_tree") or ""))
    if title is None:
        title_text = str(snapshot.get("text") or "").partition("\n")[0]
    else:
        title_text = title[1]
    context = next(
        (name for content in (title_text, names) for name, pattern in ROOM_MARKERS if re.search(pattern, content, re.I)),
        None,
    )
    if visual:
        context = "muc_luc"
    complex_step = (
        context == "khi_ap" or bool(snapshot.get("alerts"))
        or bool(ctx.get("weak_requested_upgrade")) or int(ctx.get("consecutive_failures") or 0) >= 2
    )
    return {
        "model": "gemini-3.1-flash-lite" if complex_step else cheapest_chat_model(),
        "reasoning_effort": "low" if complex_step else "none",
        "send_image": visual,
        "use_visual_decision": visual,
        "context_id": context,
        "reason": "Điều khiển hiện hành, độ phức tạp và dữ kiện hình ảnh của trang.",
    }
