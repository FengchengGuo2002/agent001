"""
图状态
"""
from typing import TypedDict, Annotated, Literal
from pydantic import BaseModel
from langchain_core.messages import AnyMessage
from langgraph.graph import add_messages

IntentLabel = Literal["pre_sales", "order_status", "after_sales", "chitchat", "unknown"]

class State(TypedDict):
    messages:Annotated[list[AnyMessage], add_messages]
    intent: IntentLabel

class Intent(BaseModel):
    intent: IntentLabel