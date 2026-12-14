"""
图节点
"""
import hashlib
from datetime import datetime

from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langgraph.graph import END
from langgraph.types import interrupt
from langchain_core.runnables import RunnableConfig

from app.graph.state import Intent, State, user_text, tool_outputs
from app.llm import llm, llm_with_tools
from app.tools.registry import TOOLS_BY_NAME
from app.data.handoff import detect_handoff
from app.data.tickets import create_ticket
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
    if not state.get("waiting_human"):
        decision = detect_handoff(state.get("intent"), user_text(state), tool_outputs(state))
        if decision.needed:
            return "handoff"
    route_messages = state["messages"][-1]
    if isinstance(route_messages, AIMessage) and route_messages.tool_calls:
        return "tools"
    return END


# 客服节点
def handoff(state: State, config: RunnableConfig) -> dict:
    decision = detect_handoff(state.get("intent"), user_text(state), tool_outputs(state))
    thread_id = config["configurable"]["thread_id"]
    text = user_text(state)
    summary = f"转人工（{decision.reason}）：{text}"
    create_ticket(f"{thread_id}:handoff:{decision.reason}", thread_id, "other", summary)
    return {
        "waiting_human": True,
        "handoff_reason": decision.reason,
        "handoff_text": text,
        "waiting_since": datetime.now().isoformat(timespec="seconds"),
        "messages": [AIMessage(content="已为您转接人工客服，请稍候。等待期间您可以继续提问。")],
    }


# 建单确认节点：模型只准备，不落库；用户确认后才写工单
def ticket_confirm(state: State, config: RunnableConfig) -> dict:
    # tools 执行完后最后一条是 ToolMessage，往前找发起调用的 AI 消息
    request = None
    for message in reversed(state["messages"]):
        if isinstance(message, ToolMessage):
            continue
        if isinstance(message, AIMessage):
            request = message
        break

    prepare_call = None
    if request is not None:
        for call in request.tool_calls:
            if call["name"] == "prepare_ticket":
                prepare_call = call
    if prepare_call is None:
        return {"messages": [AIMessage(content="建单信息不全，请重新说明。")]}

    draft = prepare_call["args"]

    approved = interrupt({
        "question": "确认提交工单？",
        "category": draft["category"],
        "summary": draft["summary"],
    })

    if not approved:
        return {"messages": [AIMessage(content="已取消，没有提交工单。")]}

    thread_id = config["configurable"]["thread_id"]
    digest = hashlib.md5(draft["summary"].encode()).hexdigest()[:8]
    idempotency_key = f"{thread_id}:{draft['category']}:{digest}"
    ticket_id, created = create_ticket(idempotency_key, thread_id, draft["category"], draft["summary"])

    if created:
        return {"messages": [AIMessage(content=f"已提交，工单号 {ticket_id}。")]}
    return {"messages": [AIMessage(content=f"这个请求之前提交过，单号 {ticket_id}。")]}


def _not_provided(args: dict, text: str) -> list[str]:
    """参数里出现、但用户原话中没有的字符串值（长度 ≥3 才算，避免误伤短词）。"""
    return [
        value
        for value in args.values()
        if isinstance(value, str) and len(value) >= 3 and value not in text
    ]


# 工具调用
def tools(state:State) -> dict:
    tool_messages = state["messages"][-1]
    result = []
    for tool in tool_messages.tool_calls:
        tool_fn = TOOLS_BY_NAME.get(tool["name"])
        if tool_fn is None:
            content = f"没有名为{tool["name"]}的工具，不要编造工具名"
        else:
            # 判断模型有没有伪造单号
            missing = _not_provided(tool["args"], user_text(state))
            if missing and tool["name"] in {"get_order", "track_logistics", "check_after_sales"}:
                content = f"参数 {missing} 未在用户消息中出现，先向用户确认，不要猜测"
            else:
                try:
                    content = tool_fn.invoke(tool["args"])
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
                if call["name"] == "prepare_ticket":
                    return "ticket_confirm"
        return "reply"
    return "reply"
