
from app.graph.build import build_graph

graph = build_graph()


def config_for(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}