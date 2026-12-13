"""
图节点
"""
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langgraph.graph import END
from langgraph.types import interrupt

from app.graph.state import Intent, State, user_text, tool_outputs
from app.llm import llm, llm_with_tools
from app.tools.registry import TOOLS_BY_NAME
from app.data.handoff import detect_handoff
from app.graph.prompts import ROUTER_PROMPT, SYSTEM_PROMPT, INTENT_PROMPTS
from app.graph.context import window_messages

# 意图路由
llm_router = llm.with_structured_output(Intent)

# 意图识别节点
def classify(state:State) -> dict:
    messages = [SystemMessage(ROUTER_PROMPT), state["messages"][-1]]
    result = llm_router.invoke(messages)
    return {"intent": result.intent}


def reply(state:State) -> dict:
    intent = state.get("intent")
    specific = INTENT_PROMPTS.get(intent, "")
    prompt = SYSTEM_PROMPT + (f"\n\n{specific}" if specific else "")
    messages = [SystemMessage(prompt), *window_messages(state["messages"])]
    answer = llm_with_tools.invoke(messages)
    return {"messages": [answer]}


# 路由节点
def route(state:State) -> str:
    decision = detect_handoff(state.get("intent"), user_text(state), tool_outputs(state))
    if decision.needed:
        return "handoff"
    route_messages = state["messages"][-1]
    if isinstance(route_messages, AIMessage) and route_messages.tool_calls:
        return "tools"
    return END


def handoff(state: State) -> dict:
    decision = detect_handoff(state.get("intent"), user_text(state), tool_outputs(state))
    human_reply = interrupt({"reason":decision.reason, "user_text":user_text(state)})
    return {"messages": [AIMessage(content=human_reply)]}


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


