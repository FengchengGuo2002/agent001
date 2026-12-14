"""
图状态
"""
from typing import TypedDict, Annotated, Literal
from pydantic import BaseModel
from langchain_core.messages import AnyMessage, HumanMessage, ToolMessage
from langgraph.graph import add_messages

IntentLabel = Literal["pre_sales", "order_status", "after_sales", "chitchat", "unknown"]

class State(TypedDict):
    messages:Annotated[list[AnyMessage], add_messages]
    intent: IntentLabel
    waiting_human: bool # 是否在等人工
    handoff_reason: str # 转人工原因
    handoff_text: str   # 当时用户原话
    waiting_since: str  # 转人工时间
    human_active: bool  # 人工是否已接管

class Intent(BaseModel):
    intent: IntentLabel

# str | list 归一化 str
def _as_text(content: str | list) -> str:
    if isinstance(content, str):
        return content
    parts = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and block.get("type") == "text":
            parts.append(block.get("text", ""))
    return "".join(parts)

def user_text(state: State) -> str:
    """最后一条用户原话；没有则空串。"""
    for message in reversed(state["messages"]):
        if isinstance(message, HumanMessage):
            return _as_text(message.content)
    return ""

def tool_outputs(state: State) -> list[str]:
    """本轮（最后一条用户消息之后）的工具返回文本。"""
    messages = state["messages"]

    # 找到最后一个HumanMessage拿后面的tool_outputs，防止拿到之前所有的
    last_index = None
    for index in range(len(messages) - 1, -1, -1):
        if isinstance(messages[index], HumanMessage):
            last_index = index
            break
    if last_index is None:
        return []

    outputs = []
    for message in messages[last_index:]:
        if isinstance(message, ToolMessage):
            outputs.append(_as_text(message.content))
    return outputs