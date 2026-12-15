from pydantic import BaseModel


class ChatRequest(BaseModel):
    thread_id: str
    message: str


class GreetRequest(BaseModel):
    thread_id: str


class HumanReplyRequest(BaseModel):
    thread_id: str
    message: str


class HandoffEndRequest(BaseModel):
    thread_id: str