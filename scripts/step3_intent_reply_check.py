from langchain_core.messages import HumanMessage

from uuid import uuid4
run_id = uuid4().hex[:8]
from app.graph.build import build_graph

graph = build_graph()

# 独立thread_id测试
QUESTIONS = [
    "你们这个涨价了没，我怎么比较划算",      # pre_sales
    "推荐个300以内的耳机",                # pre_sales
    "A1001 到哪了",                       # order_status
    "这个能退货吗",                       # after_sales
    "收到的东西和图片不一样",             # after_sales
    "在吗",                               # chitchat
    "你们老板是谁",                       # chitchat
    "今天天气怎么样",                     # chitchat / unknown
    "帮我算 2+2",                         # chitchat
]

for i, question in enumerate(QUESTIONS):

    config = {
        "configurable": {
            "thread_id": f"intent-{i}-{run_id}"
        }
    }
    result = graph.invoke({"messages":[HumanMessage(question)]}, config=config)
    print(f"[{i}] {question}")
    print("  intent:", result.get("intent"))
    print("  回复:", result["messages"][-1].content[:80].replace("\n", " "))
    print()