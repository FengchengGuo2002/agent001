"""
图节点
"""
from datetime import datetime

from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langgraph.graph import END
from langchain_core.runnables import RunnableConfig

from app.graph.state import Intent, State, user_text
from app.llm import llm, llm_with_tools
from app.tools.registry import TOOLS_BY_NAME
from app.graph.prompts import ROUTER_PROMPT, SYSTEM_PROMPT, INTENT_PROMPTS
from app.graph.context import window_messages

# 意图路由
llm_router = llm.with_structured_output(Intent)

# 意图识别节点
def classify(state:State) -> dict:
    messages = [SystemMessage(ROUTER_PROMPT), state["messages"][-1]]
    try:
        result = llm_router.invoke(messages)
    except Exception:
        return {"intent": "unknown"}
    return {"intent": result.intent}


def reply(state:State) -> dict:
    intent = state.get("intent")
    specific = INTENT_PROMPTS.get(intent, "")
    prompt = SYSTEM_PROMPT + (f"\n\n{specific}" if specific else "")
    messages = [SystemMessage(prompt), *window_messages(state["messages"])]
    try:
        answer = llm_with_tools.invoke(messages)
    except Exception:
        answer = AIMessage(content="系统暂时繁忙，请稍后再试。")
    return {"messages": [answer]}


# 路由节点
def route(state:State) -> str:
    last = state["messages"][-1]
    if isinstance(last, AIMessage) and last.tool_calls:
        return "tools"
    return END


# 转人工节点
def handoff(state: State) -> dict:
    text = user_text(state)

    reply = "已为您转接人工客服，请稍候。等待期间您可以继续提问。"
    for message in reversed(state["messages"]):
        if isinstance(message, ToolMessage) and message.name == "request_human":
            reply = message.content
            break

    return {
        "waiting_human": True,
        "handoff_reason": "explicit",
        "handoff_text": text,
        "waiting_since": datetime.now().isoformat(timespec="seconds"),
        "human_active": False,
        "messages": [AIMessage(content=reply)],
    }


def _not_provided(args: dict, text: str) -> list[str]:
    """参数里出现、但用户原话中没有的字符串值（长度 ≥3 才算，避免误伤短词）。"""
    return [
        value
        for value in args.values()
        if isinstance(value, str) and len(value) >= 3 and value not in text
    ]


# 工具调用
def tools(state:State, config: RunnableConfig) -> dict:
    tool_messages = state["messages"][-1]
    result = []
    for tool in tool_messages.tool_calls:
        tool_fn = TOOLS_BY_NAME.get(tool["name"])
        # 防护设计 防止大模型编工具名
        if tool_fn is None:
            content = f"没有名为{tool["name"]}的工具，不要编造工具名"
        else:
            # 防护设计 防止大模型编订单号
            missing = _not_provided(tool["args"], user_text(state))
            if missing and tool["name"] in {"get_order", "track_logistics", "check_after_sales"}:
                content = f"参数 {missing} 未在用户消息中出现，先向用户确认，不要猜测"
            else:
                try:
                    content = tool_fn.invoke(tool["args"], config=config)
                except Exception as e:
                    content = f"工具调用失败：{type(e).__name__}: {e}"

        result.append(ToolMessage(content=content, tool_call_id=tool["id"], name=tool["name"]))
    return {"messages":result}


def route_after_tools(state:State) -> str:
    for message in reversed(state["messages"]):
        if isinstance(message, ToolMessage):
            continue
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                if call["name"] == "request_human":
                    return "handoff"
        return "reply"
    return "reply"
