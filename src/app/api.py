from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.types import Command

from app.paths import PROJECT_ROOT
from app.graph.build import build_graph

app = FastAPI(title="GFC Agent 001")
graph = build_graph()

class ChatRequest(BaseModel):            # Post  /chat：agent回复
    thread_id: str
    message: str

class ConfirmRequest(BaseModel):          # POST /resume：工单确认的恢复
    thread_id: str
    value: bool | str

class HumanReplyRequest(BaseModel):       # POST /reply：人工客服发来的回复
    thread_id: str
    message: str

class HandoffEndRequest(BaseModel):       # POST /handoff/end：人工结束服务
    thread_id: str


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def _format(result: dict) -> dict:
    interrupts = result.get("__interrupt__")
    if interrupts:
        return {"reply": None, "interrupt": interrupts[0].value}
    last = result["messages"][-1]
    return {"reply": last.content, "interrupt": None}


@app.post("/chat")
def chat(req: ChatRequest) -> dict:
    config = _config(req.thread_id)
    state = graph.get_state(config)
    if state.values.get("human_active"):
        graph.update_state(config, {"messages": [HumanMessage(req.message)]})
        return {"reply": None, "interrupt": None}
    result = graph.invoke({"messages": [HumanMessage(req.message)]}, config)
    return _format(result)


@app.post("/resume")
def resume(req: ConfirmRequest) -> dict:
    result = graph.invoke(Command(resume=req.value), _config(req.thread_id))
    return _format(result)

@app.get("/")
def index():
    return FileResponse(PROJECT_ROOT / "src" / "app" / "static" / "index.html")


@app.get("/human-agent")
def human_agent_page():
    return FileResponse(PROJECT_ROOT / "src" / "app" / "static" / "human_agent.html")


@app.get("/handoff/pending")
def handoff_pending() -> list[dict]:
    pending = []
    threads = {
        row[0]
        for row in graph.checkpointer.conn.execute("SELECT DISTINCT thread_id FROM checkpoints")
    }
    for thread_id in threads:
        state = graph.get_state(_config(thread_id))
        values = state.values
        if not (values.get("waiting_human") or values.get("human_active")):
            continue
        pending.append({
            "thread_id": thread_id,
            "reason": values.get("handoff_reason", ""),
            "user_text": values.get("handoff_text", ""),
            "created_at": values.get("waiting_since", ""),
            "human_active": bool(values.get("human_active")),
        })
    pending.sort(key=lambda item: item["created_at"], reverse=True)
    return pending


@app.get("/threads/{thread_id}/last")
def last_message(thread_id: str) -> dict:
    state = graph.get_state(_config(thread_id))
    for message in reversed(state.values.get("messages", [])):
        if isinstance(message, AIMessage) and message.name == "human_agent":
            return {"id": message.id, "reply": message.content}
    return {"id": None, "reply": None}


def _visible_messages(state) -> list[dict]:
    items = []
    for message in state.values.get("messages", []):
        if not message.content:
            continue
        role = "user" if isinstance(message, HumanMessage) else "agent"
        items.append({"role": role, "content": message.content})
    return items


@app.get("/threads/{thread_id}/messages")
def thread_messages(thread_id: str) -> dict:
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
    return {"ok": True}


@app.post("/handoff/end")
def handoff_end(req: HandoffEndRequest) -> dict:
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
    return {"ok": True}
