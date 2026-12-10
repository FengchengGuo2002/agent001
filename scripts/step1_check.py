
from app.graph.build import build_graph
from langchain_core.messages import HumanMessage
from rich import print as rprint
QUESTIONS = ["你是谁","你能做什么","A100的订单状态","给我讲个笑话"]


def main() -> None:
    graph = build_graph()
    # for i, q in enumerate(QUESTIONS, 1):
    #     cfg = {"configurable": {"thread_id": f"prompt-{i}"}}
    #     out = graph.invoke({"messages": [HumanMessage(q)]}, cfg)
    #     print(f"--- Q{i}: {q}")
    #     print(out["messages"][-1].content)
    cfg = {"configurable": {"thread_id": "test001"}}
    response = graph.invoke({"messages": "我是谁"}, cfg)
    rprint(response)


if __name__ == "__main__":
    main()