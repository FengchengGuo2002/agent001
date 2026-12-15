from fastapi import FastAPI

from app.routers import agent, human

app = FastAPI(title="GFC Agent 001")
app.include_router(agent.router)
app.include_router(human.router)