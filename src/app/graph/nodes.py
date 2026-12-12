"""
图节点
"""
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langgraph.graph import END

from app.graph.state import Intent, State
from app.llm import llm, llm_with_tools
from app.tools.registry import TOOLS_BY_NAME
from app.graph.prompts import ROUTER_PROMPT, SYSTEM_PROMPT, INTENT_PROMPTS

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
    messages = [SystemMessage(prompt), *state["messages"]]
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


