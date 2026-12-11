from uuid import uuid4
from app.graph.build import build_graph
from langchain_core.messages import HumanMessage, AIMessage
from rich import print as rprint
graph = build_graph()



def run(turns, tag):
    config = {
        "configurable": {
            "thread_id": f"{tag}-{uuid4().hex[:8]}"
        },
        "recursion_limit": 10
    }
    print(f"\n===== {tag} =====")
    seen = 0  # 已打印到第几条，只为了算“本轮新增”
    for q in turns:
        out = graph.invoke({"messages": [HumanMessage(q)]}, config=config)
        msgs = out["messages"]

        calls = []
        for m in msgs[seen:]:
            if isinstance(m, AIMessage):
                for t in m.tool_calls:
                    calls.append((t["name"], t["args"]))
        seen = len(msgs)
        rprint(msgs)
        print(f"Q: {q}")
        print(f"  tools={calls}")
        # print(f"  A: {msgs[-1].content[:70]!r}")
        print(f"  A[{len(msgs)}]: {msgs[-1].content[:70]!r}")

# run(["帮我查下 A1001 的订单状态", "那物流呢？", "什么时候能到", "好的谢谢"], "mt")
# run(["那物流呢？"], "fresh")
run(["帮我查下 A1001 的订单状态，顺便看下物流"], "both")
