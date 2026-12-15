"""智能客服（用户侧）路由。"""
import json
from fastapi import APIRouter
from fastapi.responses import FileResponse, StreamingResponse
from langchain_core.messages import HumanMessage, AIMessage

from app.paths import PROJECT_ROOT
from app.deps import graph, config_for
from app.schemas import ChatRequest, GreetRequest

router = APIRouter(tags=["agent"])

GREETING = "您好，我是电商客服小助手，可以帮您查询订单、物流和售后问题，也可以为您转接人工客服。请问有什么可以帮您？"


def _format(result: dict) -> dict:
    return {"reply": result["messages"][-1].content}


def _sse(event: dict) -> str:
    """把事件字典编码成一条 SSE 消息。"""
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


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


# # 用户发消息：人工未接管时跑 Agent 图并返回回复；人工接管中只记录用户消息
# @router.post("/chat")
# def chat(req: ChatRequest) -> dict:
#     """用户发消息入口；人工接管期间只保存消息，不调用模型。"""
#     config = config_for(req.thread_id)
#     state = graph.get_state(config)
#     if state.values.get("human_active"):
#         graph.update_state(config, {"messages": [HumanMessage(req.message)]})
#         return {"reply": None}
#     result = graph.invoke({"messages": [HumanMessage(req.message)]}, config)
#     return _format(result)
#

# 流式对话：只向客户端推送用户可见的回复、错误和结束事件
@router.post("/chat/stream")
def chat_stream(req: ChatRequest):
    """流式对话：只给客户端推送用户可见的客服回复。"""
    config = config_for(req.thread_id)
    state = graph.get_state(config)

    # 人工接管中：只保存用户消息，没有机器人回复
    if state.values.get("human_active"):
        graph.update_state(config, {"messages": [HumanMessage(req.message)]})
        return StreamingResponse(
            iter(['data: {"type": "done"}\n\n']),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    def events():
        sent_text = False
        try:
            for chunk, metadata in graph.stream(
                {"messages": [HumanMessage(req.message)]},
                config=config,
                stream_mode="messages",
            ):
                if metadata.get("langgraph_node") != "reply":
                    continue
                if not isinstance(chunk, AIMessage) or not chunk.content:
                    continue

                sent_text = True
                data = json.dumps({"type": "message", "content": chunk.content}, ensure_ascii=False)
                yield f"data: {data}\n\n"

            # 没有走模型逐 token 的情况（如 handoff 节点直接写消息），补发最后一条
            if not sent_text:
                messages = graph.get_state(config).values.get("messages", [])
                if messages and isinstance(messages[-1], AIMessage) and messages[-1].content:
                    data = json.dumps(
                        {"type": "message", "content": messages[-1].content},
                        ensure_ascii=False,
                    )
                    yield f"data: {data}\n\n"
        except Exception:
            data = json.dumps(
                {"type": "error", "message": "系统暂时繁忙，请稍后重试。"},
                ensure_ascii=False,
            )
            yield f"data: {data}\n\n"

        yield 'data: {"type": "done"}\n\n'

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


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
