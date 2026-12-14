"""Use observed controls for routine steps and model planning for ambiguous ones."""
import re
from typing import Any, Callable, Mapping

from harness.agent.cashier_planner import plan_cashier
from harness.agent.chamber_planner import plan_chamber
from harness.agent.model_evidence import call_json
from harness.agent.shelf_planner import plan_shelf
from harness.runtime.types import Snapshot, StepContext


def _action(refs: list, pattern: str, act: str = "click_ref", field: str = "", value: str = "") -> dict | None:
    role = {"click_ref": "button", "select_ref": "combobox", "fill_ref": "textbox", "check_ref": "checkbox"}[act]
    targets = [ref for ref in refs if ref.get("role") == role and not ref.get("disabled") and re.search(pattern, ref.get("name", ""), re.I)]
    if len(targets) != 1:
        return None
    ref = targets[0]
    return {
        "type": act, "ref": ref["ref"], "name": ref["name"], "region": ref.get("region", ""),
        "field": field, "value": value, "reason": "Thao tác theo nhãn và bằng chứng của phiên hiện tại.",
    }


def _checkin_action(snapshot: Snapshot, route: Mapping[str, Any], ctx: StepContext) -> dict | None:
    if route.get("context_id") != "tien_sanh":
        return None
    refs = snapshot.get("refs") or []
    passwords = [ref for ref in refs if ref.get("role") == "textbox" and ref.get("input_type") == "password"
                 and not ref.get("disabled")]
    if len(passwords) != 1 or not passwords[0].get("region"):
        return None
    password = passwords[0]
    login = [ref for ref in refs if ref.get("region") == password["region"] and ref.get("input_type") != "password"]
    submit = _action(login, r"^(?:đăng nhập|xác thực|xác minh|kiểm tra thẻ)\b")
    trusted = ctx.get("trusted") or {}
    member = _action(login, r"^(?:mã|số)\s+(?:thẻ|thành viên|bạn đọc)\b",
                     "fill_ref", "member_id", str(trusted.get("member_id") or ""))
    booking = _action(login, r"^(?:mã|số)\s+(?:phiếu|lịch hẹn|đặt chỗ)\b",
                      "fill_ref", "booking", str(trusted.get("booking_code") or ""))
    if not submit or not member or not booking or not member["value"] or not booking["value"]:
        return None

    progress = (ctx.get("memory") or {}).get("progress_log") or {}
    last = (progress.get("tried_actions_log") or [{}])[-1]
    if last.get("name") == submit["name"] and last.get("region") == submit["region"] and last.get("ok"):
        return {"type": "done", "reason": "Đã gửi biểu mẫu xác thực. Trang chưa mở cửa."}

    form = ctx.get("form_values") or {}
    for field in (member, booking):
        if field["value"] != form.get(field["field"]):
            return field
    if (last.get("name"), last.get("region"), last.get("action_type"), last.get("ok")) == (
        password["name"], password["region"], "fill_ref", True,
    ):
        return submit
    return _action([password], r".+", "fill_ref", "password", "{{VAULT_PASSWORD}}")


def run_agent_step(
    snapshot: Snapshot, route: Mapping[str, Any], ctx: StepContext,
    llm_tools: Mapping[str, Callable[..., Any]],
) -> dict[str, Any] | None:
    local = (
        _checkin_action(snapshot, route, ctx)
        or plan_cashier(snapshot, route, ctx, _action)
        or plan_shelf(snapshot, route, ctx, llm_tools, _action)
        or plan_chamber(snapshot, route, ctx, llm_tools, _action)
    )
    if local is not None:
        return local
    memory = ctx.get("memory")
    visits = 1
    if memory is not None:
        history = memory.setdefault("_fallback_visits", {})
        title = str(snapshot.get("text") or "").partition("\n")[0]
        controls = tuple(sorted((ref.get("role") or "", ref.get("name") or "", ref.get("region") or "",
                                 str(ref.get("aria_invalid")), str(ref.get("checked")))
                                for ref in (snapshot.get("refs") or [])))
        form = tuple(sorted((ctx.get("form_values") or {}).items()))
        signature = repr((title, controls, form, ctx.get("last_submit_decision")))
        history[signature] = history.get(signature, 0) + 1
        visits = history[signature]
    if visits > 4:
        return {"type": "done", "reason": "Trang quay lại cùng trạng thái mà không có bằng chứng hay trường mới."}

    user_text = str(ctx.get("compressed_prompt") or "")
    if visits > 1:
        user_text += "\nTrạng thái này đã lặp. Đối chiếu các bước gần nhất và chọn bước khác có chứng cứ mới."
    parsed = call_json(
        llm_tools,
        system_prompt=llm_tools["compose_system_prompt"](route.get("context_id")),
        user_text=user_text,
        model="gemini-3.8-flash" if visits > 2 else str(route.get("model") or ""),
        reasoning_effort="low" if visits > 2 else str(route.get("reasoning_effort") or "default"),
        max_output_tokens=route.get("max_output_tokens"),
        temperature=route.get("temperature"),
        send_image=bool(route.get("send_image") and not route.get("use_visual_decision")),
    )
    return dict(parsed) if parsed else {"type": "wait", "reason": "Chưa nhận được hành động hợp lệ. Quan sát lại."}
