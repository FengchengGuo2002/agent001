"""
图构建，图状态， 节点， 模型
"""
from app.config import settings
from typing import TypedDict, Annotated

from langchain_openai import ChatOpenAI
from langchain_core.messages import AnyMessage, HumanMessage

from langgraph.graph import add_messages
from langgraph.graph import StateGraph
from langgraph.graph import START, END


from langgraph.checkpoint.memory import InMemorySaver


# from dotenv import load_dotenv
# load_dotenv(override=True)

# 大模型
llm = ChatOpenAI(
    model=settings.model_name,
    base_url=settings.openai_base_url,
    api_key=settings.openai_api_key,
    temperature=0,
)

# 短期记忆
checkpoint = InMemorySaver()

# 定义图状态
class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]


# 节点
def reply(state:State) -> dict:
    answer = llm.invoke(state["messages"])
    return {"messages": [answer]}


def build_graph():
    # 创建状态图
    builder = StateGraph(State)
    # 添加节点和边
    builder.add_node("reply", reply)
    builder.add_edge(START, "reply")
    builder.add_edge("reply", END)
    # 编译图
    graph = builder.compile(checkpointer=checkpoint)
    return graph

# 记忆需要带cfg = {"configurable": {"thread_id": "u01"}}
# graph.invoke({"messages": [HumanMessage("你好，你是谁")]}, cfg)
