"""人工客服工作台路由。"""
from fastapi import APIRouter
from fastapi.responses import FileResponse
from langchain_core.messages import HumanMessage, AIMessage

from app.paths import PROJECT_ROOT
from app.deps import graph, config_for
from app.schemas import HumanReplyRequest, HandoffEndRequest
from app.data.tickets import list_tickets, get_ticket_by_thread, update_ticket_status

router = APIRouter(tags=["human"])


# 人工工作台页面：返回静态工作台 HTML
@router.get("/human-agent")
def human_agent_page():
    """返回人工客服工作台页面。"""
    return FileResponse(
        PROJECT_ROOT / "src" / "app" / "static" / "human_agent.html",
        headers={"Cache-Control": "no-store"},
    )


# 人工工作台列表：返回工单，并附带该会话是否在等待人工/人工接管中
@router.get("/tickets")
def tickets() -> list[dict]:
    """返回工单列表及对应会话的人工接管状态。"""
    items = list_tickets()
    for item in items:
        values = graph.get_state(config_for(item["thread_id"])).values
        item["waiting_human"] = bool(values.get("waiting_human"))
        item["human_active"] = bool(values.get("human_active"))
    return items


def _visible_messages(state) -> list[dict]:
    """人工工作台可见消息：用户、智能客服、人工客服；过滤工具消息。"""
    items = []
    for message in state.values.get("messages", []):
        if not message.content:
            continue
        if isinstance(message, HumanMessage):
            role = "user"
        elif isinstance(message, AIMessage):
            role = "human" if message.name == "human_agent" else "bot"
        else:
            continue
        items.append({"role": role, "content": message.content})
    return items


# 人工工作台会话详情：仅等待人工或人工接管中返回消息
@router.get("/threads/{thread_id}/messages")
def thread_messages(thread_id: str) -> dict:
    """返回人工工作台需要的会话详情和消息历史。"""
    state = graph.get_state(config_for(thread_id))
    if not (state.values.get("waiting_human") or state.values.get("human_active")):
        return {"pending": False, "human_active": False, "messages": []}
    return {
        "pending": bool(state.values.get("waiting_human")),
        "human_active": bool(state.values.get("human_active")),
        "messages": _visible_messages(state),
    }


# 人工发送回复：写入人工消息、切到人工接管中，并把工单状态推进到 processing
@router.post("/reply")
def reply(req: HumanReplyRequest) -> dict:
    """人工客服发送回复；把会话标记为人工接管中并写入人工消息。"""
    config = config_for(req.thread_id)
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


# 人工结束服务：写结束提示、切回智能客服，并把工单状态推进到 closed
@router.post("/handoff/end")
def handoff_end(req: HandoffEndRequest) -> dict:
    """人工客服结束服务；把会话交还给 Agent 并关闭工单。"""
    config = config_for(req.thread_id)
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
