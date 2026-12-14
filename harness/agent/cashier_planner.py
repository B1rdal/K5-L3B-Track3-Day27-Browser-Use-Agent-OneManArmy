"""Plan safe cashier transitions with a bounded retry on unchanged forms."""
import re
from typing import Any, Callable, Mapping

from harness.agent.cashier_controls import (
    CASHIER_ENTRY, PAY_BUTTON, RECEIPT_BUTTON, RETRY_BUTTON, WALLET_ENTRY, cashier_fields, payment_field, stamp_from_label,
)
from harness.agent.panel_evidence import CLOSE_PANEL
from harness.agent.payment_facts import payment_fact
from harness.runtime.memory_schema import values_match


def _action_for(ref: Mapping[str, Any], action: Callable, act: str, field: str, value: str = "") -> dict | None:
    return action([ref], rf"^{re.escape(ref.get('name', ''))}$", act, field, value)


def _stop(reason: str) -> dict:
    return {"type": "done", "reason": reason}


def _cashier_progress(snapshot: Mapping[str, Any], ctx: Mapping[str, Any], fields: Mapping[str, Any], local: dict | None) -> dict | None:
    memory = ctx.get("memory")
    if memory is None or (local and local.get("type") in ("done", "request_handoff")):
        return local
    state = memory.setdefault("_cashier_progress", {})
    form = ctx.get("form_values") or {}
    # Ignore snapshot ref IDs and transient timer text when identifying the same workflow state.
    signature = str(hash((
        tuple(sorted((ref.get("role", ""), ref.get("name", ""), ref.get("region", ""), str(ref.get("checked")))
                     for ref in snapshot.get("refs", []))),
        tuple(sorted((str(key), str(value)) for key, value in form.items())),
        tuple(sorted(fields)),
        tuple(payment_fact(memory, field) for field in ("artifact_stamp", "receiver", "amount")),
        ctx.get("submit_count", 0),
        ctx.get("last_submit_decision", ""),
    )))
    history = state.setdefault("visits", {})
    history[signature] = history.get(signature, 0) + 1
    if history[signature] > 3:
        return _stop("Biểu mẫu và bằng chứng không đổi sau ba lần quan sát trạng thái này. Dừng an toàn.")
    return local


def plan_cashier(
    snapshot: Mapping[str, Any], route: Mapping[str, Any], ctx: Mapping[str, Any], action: Callable,
) -> dict | None:
    refs = snapshot.get("refs") or []
    if any(ref.get("autocomplete") == "one-time-code" for ref in refs):
        return {"type": "request_handoff", "reason": "Trang đã hiện ô xác thực của chủ thẻ."}
    fields = cashier_fields(refs)
    stamp_present = any(payment_field(ref) == "artifact_stamp" for ref in refs)
    entry = action(refs, CASHIER_ENTRY)
    wallet = action(refs, WALLET_ENTRY)
    if not (stamp_present or (entry and wallet) or route.get("context_id") == "thu_ngan"):
        return None

    def checked(local: dict | None) -> dict | None:
        return _cashier_progress(snapshot, ctx, fields, local)

    memory = ctx.get("memory") or {}
    decision = ctx.get("last_submit_decision")
    if decision == "ABORT_ERROR":
        return _stop("Dừng theo kết luận đối soát.")
    if decision == "PROCEED_TO_OTP":
        return checked(action(refs, RECEIPT_BUTTON))
    if decision == "RETRY_SUBMIT_ONCE":
        retry = action(refs, RETRY_BUTTON, field="pay")
        if retry:
            return checked(retry)

    if (stamp_present or (entry and wallet)) and not payment_fact(memory, "artifact_stamp"):
        return _stop("Chưa xác thực mã tem từ phòng kệ. Dừng trước khi gửi cọc.")

    dismiss = action([ref for ref in refs if ref.get("in_dialog")], r"^(?:đóng|bỏ qua|đã hiểu|tiếp tục)\b")
    if dismiss:
        return checked(dismiss)

    wallet_verified = payment_fact(memory, "receiver") and payment_fact(memory, "amount")
    if not stamp_present:
        close_wallet = action(refs, CLOSE_PANEL + WALLET_ENTRY.removeprefix("^"))
        if close_wallet:
            return checked(close_wallet) if wallet_verified else checked(None)
        if entry and wallet:
            return checked(entry if wallet_verified else wallet)
        return checked(None)

    if not wallet_verified:
        # The model can open the terminal before the wallet. Return to the wallet before any payment.
        close_terminal = action(refs, CLOSE_PANEL + CASHIER_ENTRY.removeprefix("^"))
        return checked(close_terminal) if close_terminal and wallet else checked(None)

    form = ctx.get("form_values") or {}
    for field, act in (("artifact_stamp", "select_ref"), ("receiver", "fill_ref"), ("amount", "fill_ref")):
        expected = payment_fact(memory, field)
        if not expected or field not in fields:
            return checked(None)
        if field == "artifact_stamp":
            matching = [label for label in (fields[field].get("options") or []) if stamp_from_label(label) == expected.upper()]
            if len(matching) != 1:
                return checked(None)
            expected = matching[0]
        if not values_match(expected, form.get(field)):
            return checked(_action_for(fields[field], action, act, field, expected))

    wallet_field = fields.get("wallet_source")
    if wallet_field and not form.get("wallet_source"):
        options = [option for option in (wallet_field.get("options") or [])
                   if re.search(r"ví (?:thành viên|hội viên|chính|(?:của )?chủ thẻ|đã (?:ủy|uỷ) quyền)", option, re.I)]
        return checked(_action_for(wallet_field, action, "select_ref", "wallet_source", options[0]) if len(options) == 1 else None)

    pledge_field = fields.get("return_pledge")
    if pledge_field and not form.get("return_pledge"):
        return checked(_action_for(pledge_field, action, "check_ref", "return_pledge"))

    region = fields["artifact_stamp"].get("region")
    scoped = [ref for ref in refs if ref.get("region") == region]
    pay = action(scoped, PAY_BUTTON, field="pay") or action(refs, PAY_BUTTON, field="pay")
    return checked(pay)
