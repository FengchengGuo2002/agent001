from langchain_core.tools import tool


@tool
def prepare_ticket(category: str, summary: str) -> str:
    """用户明确要求提交工单或申请人工处理时调用。

    category 取值：refund / logistics / quality / other。
    summary 用一句话概括用户的问题。
    只有用户明确要求提交工单或申请人工处理时才调用；用户只是提出退款、
    退货、投诉或反馈质量问题时，不要自动调用。
    """
    return f"PREPARED|{category}|{summary}"