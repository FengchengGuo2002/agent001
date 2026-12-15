from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from app.data.tickets import create_ticket


@tool
def request_human(config: RunnableConfig) -> str:
    """用户明确要求转接人工客服或申请人工客服时调用。

    调用会创建工单并转接人工客服（重复请求复用同一张工单）。
    用户只是投诉、退款、反馈质量问题但没有明确要求人工时，不要调用。
    """
    thread_id = config["configurable"]["thread_id"]
    create_ticket(f"{thread_id}:handoff", thread_id, "other", "用户要求转人工客服")
    return "已为您转接人工客服，请稍候。等待期间您可以继续提问。"