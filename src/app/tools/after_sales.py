from datetime import date
from langchain_core.tools import tool

from app.data.policies import judge_after_sales

@tool
def check_after_sales(order_id: str) -> str:
    """判定订单是否在售后窗口内：签收时间、无理由退货窗口、质量问题窗口。

    用户提出退货、换货、退款或质量问题，且**已给出订单号**时使用。
    用户没有提供订单号时不要调用本工具，先反问。

    Args:
        order_id: 用户消息里出现的订单号，格式为 A 加 4 位数字。
            必须由用户提供，不要猜测，也不要套用示例值。
    """
    return judge_after_sales(order_id, date.today())