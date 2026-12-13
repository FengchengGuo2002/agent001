
from uuid import uuid4
from langchain_core.messages import HumanMessage
from app.graph.build import build_graph

g = build_graph()
for q in ["A1003 能退货吗", "你们有卖自行车的吗"]:
    out = g.invoke({"messages": [HumanMessage(q)]},
                   {"configurable": {"thread_id": "diag-" + uuid4().hex[:8]}})
    print("=" * 50)
    print("Q:", q, "| intent:", out.get("intent"))
    for m in out["messages"]:
        print(type(m).__name__, "|", getattr(m, "tool_calls", None), "|", repr(m.content)[:300])
