from fastapi import FastAPI
from pydantic import BaseModel
from langchain_core.messages import HumanMessage
from langgraph.types import Command

from app.graph.build import build_graph

app = FastAPI(title="GFC Agent 001")
graph = build_graph()

class ChatRequest(BaseModel):
    thread_id: str
    message: str


class ResumeRequest(BaseModel):
    thread_id: str
    value: bool | str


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
    result = graph.invoke({"messages": [HumanMessage(req.message)]}, _config(req.thread_id))
    return _format(result)


@app.post("/resume")
def resume(req: ResumeRequest) -> dict:
    result = graph.invoke(Command(resume=req.value), _config(req.thread_id))
    return _format(result)

