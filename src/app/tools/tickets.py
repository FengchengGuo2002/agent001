from langchain_core.tools import tool


@tool
def prepare_ticket(category: str, summary: str) -> str:
    """准备提交一张人工工单，需要用户确认后才真正建单。

    category 取值：refund / logistics / quality / other。
    summary 用一句话概括用户的问题。
    只要用户表达退款、退货、换货、投诉、开票、要人工处理中的任意一种，
    就必须调用本工具。调用后系统会自动向用户确认，不需要你在回复里先询问。
    """
    return f"PREPARED|{category}|{summary}"