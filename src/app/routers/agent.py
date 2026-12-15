"""智能客服（用户侧）路由。"""
from fastapi import APIRouter
from fastapi.responses import FileResponse
from langchain_core.messages import HumanMessage, AIMessage

from app.paths import PROJECT_ROOT
from app.deps import graph, config_for
from app.schemas import ChatRequest, GreetRequest

router = APIRouter(tags=["agent"])

GREETING = "您好，我是电商客服小助手，可以帮您查询订单、物流和售后问题，也可以为您转接人工客服。请问有什么可以帮您？"


def _format(result: dict) -> dict:
    return {"reply": result["messages"][-1].content}


# 新会话欢迎语：页面首次打开时写入一条欢迎语，已有历史则不再重复
@router.post("/greet")
def greet(req: GreetRequest) -> dict:
    """首次进入会话时写入欢迎语，避免重复写入。"""
    config = config_for(req.thread_id)
    state = graph.get_state(config)
    if state.values.get("messages"):
        return {"created": False}
    graph.update_state(config, {"messages": [AIMessage(content=GREETING)]}, as_node="reply")
    return {"created": True}


# 用户发消息：人工未接管时跑 Agent 图并返回回复；人工接管中只记录用户消息
@router.post("/chat")
def chat(req: ChatRequest) -> dict:
    """用户发消息入口；人工接管期间只保存消息，不调用模型。"""
    config = config_for(req.thread_id)
    state = graph.get_state(config)
    if state.values.get("human_active"):
        graph.update_state(config, {"messages": [HumanMessage(req.message)]})
        return {"reply": None}
    result = graph.invoke({"messages": [HumanMessage(req.message)]}, config)
    return _format(result)


# 用户聊天页面：返回静态首页 HTML
@router.get("/")
def index():
    """返回用户聊天页面。"""
    return FileResponse(
        PROJECT_ROOT / "src" / "app" / "static" / "index.html",
        headers={"Cache-Control": "no-store"},
    )


# 用户页轮询人工回复：返回该会话最近一条人工客服消息
@router.get("/threads/{thread_id}/last")
def last_message(thread_id: str) -> dict:
    """返回最近一条人工客服回复，供用户页面轮询显示。"""
    state = graph.get_state(config_for(thread_id))
    for message in reversed(state.values.get("messages", [])):
        if isinstance(message, AIMessage) and message.name == "human_agent":
            return {"id": message.id, "reply": message.content}
    return {"id": None, "reply": None}


# 用户页恢复历史：返回该会话中用户、智能客服、人工客服的全部可显示消息
@router.get("/threads/{thread_id}/history")
def thread_history(thread_id: str) -> dict:
    """返回用户页面恢复对话所需的完整消息列表。"""
    state = graph.get_state(config_for(thread_id))
    items = []
    for message in state.values.get("messages", []):
        if not message.content:
            continue
        if isinstance(message, HumanMessage):
            items.append({"role": "user", "content": message.content})
        elif isinstance(message, AIMessage):
            role = "human" if message.name == "human_agent" else "bot"
            items.append({"role": role, "content": message.content})
    return {"messages": items}
