from langchain_core.tools import tool


@tool
def request_human() -> str:
    """仅当用户明确要求转接人工客服或申请人工客服时调用。

    用户只是投诉、退款、反馈质量问题但没有明确要求人工时，不要调用。
    """
    return "已请求转接人工客服。"