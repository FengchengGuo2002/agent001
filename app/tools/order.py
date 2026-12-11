from langchain_core.tools import tool

from app.data.orders import ORDERS
from app.data.logistics import LOGISTICS

@tool
def get_order(order_id:str) -> str:
    """
    查询订单基础信息：状态、金额、下单时间。

    用户询问订单状态、金额、下单时间，且**已给出订单号**时使用。
    只查订单本身，不查物流轨迹；用户已给出订单号时使用。

    Args:
        order_id: 用户消息里出现的订单号，格式为 A 加 4 位数字。
            必须由用户提供，不要猜测，也不要套用示例值。
    """
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return f"没有查询到{order_id}， 请核对订单号"
    return (f"订单{order["order_id"]}|{order["status"]}|{order["carrier"]}"
            f"|{order["tracking_no"]}|金额{order["amount"]}|下单时间{order["created_at"]}")

@tool
def track_logistics(order_id:str) -> str:
    """查询订单的物流轨迹：承运商、运单号、当前状态、最新节点、预计到达时间。

    用户问“到哪了”“什么时候到”“物流进度”，且**已给出订单号**时使用。
    用户没有提供订单号时不要调用本工具，先反问。

    Args:
        order_id: 用户消息里出现的订单号，格式为 A 加 4 位数字。
            必须由用户提供，不要猜测，也不要套用示例值。
    """
    info = LOGISTICS.get(order_id.strip().upper())
    if info is None:
        return f"订单 {order_id} 暂无物流信息（未发货或单号有误），请核实订单状态。"
    return (
        f"订单 {order_id}｜{info['carrier']} {info['tracking_no']}"
        f"｜{info['status']}｜{info['latest']}｜{info['eta']}"
    )