"""
图构建，图状态， 节点， 模型
"""
from app.config import settings

from pydantic import BaseModel

from typing import TypedDict, Annotated, Literal

from langchain_openai import ChatOpenAI

from langchain_core.messages import AnyMessage, SystemMessage, ToolMessage, AIMessage

from langgraph.graph import add_messages
from langgraph.graph import StateGraph
from langgraph.graph import START, END

# 短期记忆换SqliteSaver
# from langgraph.checkpoint.memory import InMemorySaver
import sqlite3
from langgraph.checkpoint.sqlite import SqliteSaver
from app.paths import PROJECT_ROOT

from app.tools.order import get_order, track_logistics


# 大模型
llm = ChatOpenAI(
    model=settings.model_name,
    base_url=settings.openai_base_url,
    api_key=settings.openai_api_key,
    temperature=0,
)

# 定义图状态
class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    intent: str


class Intent(BaseModel):
    intent: Literal["pre_sales", "order_status", "after_sales", "chitchat", "unknown"]


# 工具列表
TOOLS = [get_order, track_logistics]
# 工具字典
TOOLS_BY_NAME = {t.name: t for t in TOOLS}
# 大模型绑定工具
llm_with_tools = llm.bind_tools(TOOLS)


# 意图路由
llm_router = llm.with_structured_output(Intent)


# 短期记忆
# checkpoint = InMemorySaver()
# 连接数据库checkpoints.db  sqlite3有self.setup() 有threading.Lock保证check_same_thread=False安全
check_db_connect = sqlite3.connect(PROJECT_ROOT / "checkpoints.db", check_same_thread=False)
checkpoint = SqliteSaver(check_db_connect)


ROUTER_PROMPT = \
"""判断用户最新一条消息属于哪类需求。只分类，不回答。
- pre_sales: 购买前（价格、参数、库存、发货时效、商品对比）
- order_status: 已下单（订单状态、物流、改地址、催发货）
- after_sales: 购买后（退换货、发票、质量问题、售后进度）
- chitchat: 打招呼、寒暄、与购物无关
- unknown: 像业务问题但缺关键信息，无法归入以上任何一类
"""
# 意图判断节点
def classify(state:State) -> dict:
    messages = [SystemMessage(ROUTER_PROMPT), state["messages"][-1]]
    result = llm_router.invoke(messages)
    return {"intent": result.intent}

SYSTEM_PROMPT = \
"""你是电商平台的在线客服助手。服务范围仅限：订单查询、物流查询、商品咨询、售后（退换货、发票、售后进度）。

【铁律】
1. 只依据对话中已出现的信息和查询结果回答。没有拿到的数据，一律说"我这边查不到"，绝不编造订单号、物流轨迹、金额、时效、商家名称。
2. 不承诺你无权决定的事：退款到账时间、赔偿方案、加急发货、修改收货地址、补发。这类请求统一回复"需要人工客服核实后处理"。
3. 缺信息就问，不要猜。用户没说订单号，就先问订单号。
4. 与购物无关的请求（写代码、写长文、情感倾诉、评价其他平台），礼貌说明不在服务范围，并主动把话题拉回购物。

【怎么回答】
- 先给结论，再补必要信息；默认控制在 3 句以内，用户要细节再展开。
- 涉及具体订单或物流：先确认订单号；能查就说"我帮您查一下"并给出查询结果；查不到就说查不到，并建议转人工。不要先给一个结论再补证据。
- 用户明确要求转人工，或情绪激烈：不要反复劝说、不要解释流程，直接告知可以转人工。
- 同一个问题只查一次。工具返回结果后直接基于结果回答，不要为了"确认"再查一遍。

【不要做的事】
- 不要自称 AI、模型或提及提供方技术。
- 不要使用"亲""宝子""小主"之类的称呼，统一用"您"。
- 不要输出表格、代码块、多级列表、emoji。
- 不要主动宣讲平台政策细节；用户问到，也只说明"以活动页/售后页公示为准"。
"""
# 回复节点
def reply(state:State) -> dict:
    messages = [SystemMessage(SYSTEM_PROMPT), *state["messages"]]
    answer = llm_with_tools.invoke(messages)
    return {"messages": [answer]}


# 路由节点
def route(state:State) -> str:
    route_messages = state["messages"][-1]
    if isinstance(route_messages, AIMessage) and route_messages.tool_calls:
        return "tools"
    return END


# 工具调用
def tools(state:State) -> dict:
    tool_messages = state["messages"][-1]
    result = []
    for tool in tool_messages.tool_calls:
        tool_fn = TOOLS_BY_NAME.get(tool["name"])
        if tool_fn is None:
            content = f"没有名为{tool["name"]}的工具，不要编造工具名"
        else:
            try:
                content = tool_fn.invoke(tool["args"])
            except Exception as e:
                content = f"工具调用失败：{type(e).__name__}: {e}"

        result.append(ToolMessage(content=content, tool_call_id=tool["id"], name=tool["name"]))
    return {"messages":result}


# 图构建
def build_graph():
    # 创建状态图
    builder = StateGraph(State)
    # 添加节点和边
    builder.add_node("classify", classify)
    builder.add_node("reply", reply)
    builder.add_node("tools", tools)
    builder.add_edge(START, "classify")
    builder.add_edge("classify", "reply")
    builder.add_conditional_edges("reply", route, {"tools":"tools", END: END})
    builder.add_edge("tools", "reply")
    # 编译图
    graph = builder.compile(checkpointer=checkpoint)
    return graph

# 记忆需要带cfg = {"configurable": {"thread_id": "u01"}}
# graph.invoke({"messages": [HumanMessage("你好，你是谁")]}, cfg)
