from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel
from langchain_core.messages import HumanMessage, AIMessage

from app.paths import PROJECT_ROOT
from app.graph.build import build_graph
from app.data.tickets import list_tickets, get_ticket_by_thread, update_ticket_status

app = FastAPI(title="GFC Agent 001")
graph = build_graph()

class ChatRequest(BaseModel):            # Post  /chat：agent回复
    thread_id: str
    message: str

class HumanReplyRequest(BaseModel):       # POST /reply：人工客服发来的回复
    thread_id: str
    message: str

class HandoffEndRequest(BaseModel):       # POST /handoff/end：人工结束服务
    thread_id: str

class GreetRequest(BaseModel):            # POST /greet：新会话欢迎语
    thread_id: str


GREETING = "您好，我是电商客服小助手，可以帮您查询订单、物流和售后问题，也可以为您转接人工客服。请问有什么可以帮您？"


def _config(thread_id: str) -> dict:
    # 把会话 ID 包成 LangGraph 需要的 config 格式
    return {"configurable": {"thread_id": thread_id}}


@app.post("/greet")
def greet(req: GreetRequest) -> dict:
    """新会话第一次打开页面时写入一条欢迎语；已有对话则不重复写入。"""
    config = _config(req.thread_id)
    state = graph.get_state(config)
    if state.values.get("messages"):
        return {"created": False}
    graph.update_state(config, {"messages": [AIMessage(content=GREETING)]}, as_node="reply")
    return {"created": True}


def _format(result: dict) -> dict:
    # 取图最后一次输出的最后一条消息作为回复
    return {"reply": result["messages"][-1].content}


@app.post("/chat")
def chat(req: ChatRequest) -> dict:
    """用户发消息入口。

    人工客服已接管（human_active）时，只把用户消息写入会话，不调用模型；
    否则把消息交给 Agent 图处理，返回最后一条回复。
    """
    config = _config(req.thread_id)
    state = graph.get_state(config)
    if state.values.get("human_active"):
        graph.update_state(config, {"messages": [HumanMessage(req.message)]})
        return {"reply": None}
    result = graph.invoke({"messages": [HumanMessage(req.message)]}, config)
    return _format(result)


@app.get("/")
def index():
    """返回用户聊天页面。"""
    return FileResponse(
        PROJECT_ROOT / "src" / "app" / "static" / "index.html",
        headers={"Cache-Control": "no-store"},
    )


@app.get("/human-agent")
def human_agent_page():
    """返回人工客服工作台页面。"""
    return FileResponse(
        PROJECT_ROOT / "src" / "app" / "static" / "human_agent.html",
        headers={"Cache-Control": "no-store"},
    )


@app.get("/tickets")
def tickets() -> list[dict]:
    """返回工单列表，并附带每个工单对应会话的人工接管状态。"""
    items = list_tickets()
    for item in items:
        values = graph.get_state(_config(item["thread_id"])).values
        item["waiting_human"] = bool(values.get("waiting_human"))
        item["human_active"] = bool(values.get("human_active"))
    return items


@app.get("/threads/{thread_id}/last")
def last_message(thread_id: str) -> dict:
    """返回该会话最近一条人工客服回复，供用户页面轮询显示。"""
    state = graph.get_state(_config(thread_id))
    for message in reversed(state.values.get("messages", [])):
        if isinstance(message, AIMessage) and message.name == "human_agent":
            return {"id": message.id, "reply": message.content}
    return {"id": None, "reply": None}


def _visible_messages(state) -> list[dict]:
    """人工工作台只看两类消息：用户消息、人工客服回复"""
    items = []
    for message in state.values.get("messages", []):
        if not message.content:
            continue
        if isinstance(message, HumanMessage):
            role = "user"
        elif isinstance(message, AIMessage) and message.name == "human_agent":
            role = "agent"
        else:
            continue
        items.append({"role": role, "content": message.content})
    return items


@app.get("/threads/{thread_id}/history")
def thread_history(thread_id: str) -> dict:
    """返回用户页面需要恢复的对话记录：用户、Agent、人工客服消息。"""
    state = graph.get_state(_config(thread_id))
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


@app.get("/threads/{thread_id}/messages")
def thread_messages(thread_id: str) -> dict:
    """返回人工工作台需要的会话详情；只有等待人工或人工接管中才返回消息。"""
    state = graph.get_state(_config(thread_id))
    if not (state.values.get("waiting_human") or state.values.get("human_active")):
        return {"pending": False, "human_active": False, "messages": []}
    return {
        "pending": bool(state.values.get("waiting_human")),
        "human_active": bool(state.values.get("human_active")),
        "messages": _visible_messages(state),
    }

@app.post("/reply")
def reply(req: HumanReplyRequest) -> dict:
    """人工客服发送回复；把会话标记为人工接管中，并写入一条人工客服消息。"""
    config = _config(req.thread_id)
    state = graph.get_state(config)
    text = req.message.strip()
    if not (state.values.get("waiting_human") or state.values.get("human_active")) or not text:
        return {"ok": False}
    graph.update_state(
        config,
        {
            "messages": [AIMessage(content=text, name="human_agent")],
            "waiting_human": False,
            "human_active": True,
        },
        as_node="reply",
    )
    ticket = get_ticket_by_thread(req.thread_id)
    if ticket is not None and ticket["status"] == "open":
        update_ticket_status(ticket["ticket_id"], "processing")
    return {"ok": True}


@app.post("/handoff/end")
def handoff_end(req: HandoffEndRequest) -> dict:
    """人工客服结束服务；把会话交还给 Agent，并写入一条结束提示。"""
    config = _config(req.thread_id)
    state = graph.get_state(config)
    if not state.values.get("human_active"):
        return {"ok": False}
    graph.update_state(
        config,
        {
            "messages": [AIMessage(content="人工服务已结束，已转回智能助手。", name="human_agent")],
            "human_active": False,
        },
        as_node="reply",
    )
    ticket = get_ticket_by_thread(req.thread_id)
    if ticket is not None:
        update_ticket_status(ticket["ticket_id"], "closed")
    return {"ok": True}
