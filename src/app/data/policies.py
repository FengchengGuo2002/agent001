"""售后政策判定：纯规则，不依赖模型和网络。"""
from datetime import date, datetime
from app.data.orders import ORDERS

RETURN_WINDOW_DAYS = 7
QUALITY_WINDOW_DAYS = 30

POLICY_TEXT = {
    "return": "自签收次日起 7 天内，商品完好可申请无理由退货，退回运费由买家承担。",
    "quality": "签收次日起 30 天内出现质量问题，可申请退换，运费由商家承担。",
    "refund": "退款到账时间以售后页公示为准，客服不承诺具体到账时间。",
}


def _parse_day(text: str) -> date:
    return datetime.strptime(text, "%Y-%m-%d %H:%M").date()


def judge_after_sales(order_id: str, today: date) -> str:
    """返回售后判定的可读结论。today 由调用方注入，便于测试固定日期。"""
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return f"没有查询到{order_id}，请核对订单号"

    if order["delivered_at"] == "—":
        return f"订单{order['order_id']}当前状态为{order['status']}，尚未签收，暂不适用退货窗口。"

    # 窗口按自然日计算：签收当天为第 0 天，第 7 天结束前均可退
    days = (today - _parse_day(order["delivered_at"])).days
    lines = [f"订单{order['order_id']}｜签收于{order['delivered_at']}｜距签收{days}天。"]

    if days <= RETURN_WINDOW_DAYS:
        lines.append(f"在无理由退货窗口内（{RETURN_WINDOW_DAYS}天）：{POLICY_TEXT['return']}。")
    else:
        lines.append(f"已超出无理由退货窗口（{RETURN_WINDOW_DAYS}天）。")

    if days <= QUALITY_WINDOW_DAYS:
        lines.append(f"质量问题仍在窗口内（{QUALITY_WINDOW_DAYS}天）：{POLICY_TEXT['quality']}。")
    else:
        lines.append(f"质量问题窗口也已超出（{QUALITY_WINDOW_DAYS}天），需转人工核实。")

    lines.append("涉及退款金额与到账时间：转人工核实，不代客服承诺。")
    return "".join(lines)