from langchain_core.messages import HumanMessage
from uuid import uuid4

from app.graph.build import build_graph

graph = build_graph()
run_id = uuid4().hex[:8]

QUESTIONS = [
    "A1003 能退货吗",          # 超期，只能转人工
    "A1001 能退货吗",          # 未签收
    "A1004 能退吗",            # 在窗口内（靠近运行日期会漂移，仅人工看）
    "我买的东西坏了，怎么赔",   # 无单号，应先要订单号
]

for i, question in enumerate(QUESTIONS):
    cfg = {"configurable": {"thread_id": f"as-{i}-{run_id}"}}
    result = graph.invoke({"messages": [HumanMessage(question)]}, cfg)
    print(f"[{i}] {question}")
    print("  intent:", result.get("intent"))
    print("  回复:", result["messages"][-1].content[:100].replace("\n", " "))
    print()