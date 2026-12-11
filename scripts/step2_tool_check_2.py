from app.graph.build import build_graph
from langchain_core.messages import HumanMessage

from uuid import uuid4
thread_id = f"case-{id}-{uuid4().hex[:8]}"

graph = build_graph()

config = {
    "configurable":{
        "thread_id":thread_id
    },
    "recursion_limit":8
}

cases = ["帮我查下 A1001 的订单状态", "我的快递到哪了？", "帮我查下 A9999"]
# for index, question in enumerate(cases):
#     response = graph.invoke(
#         {"messages":[HumanMessage(question)]},
#         {**config, "configurable":{"thread_id":f"case_{index}"}}
#     )
#     msgs = response["messages"]
#     print(f"\n--- {question}  (messages={len(msgs)}) ---")
#     print("final:", repr(msgs[-1].content))
#
response = graph.invoke(
        {"messages":[HumanMessage("帮我查下 A1001 的订单状态")]},
        config=config
    )
msgs = response["messages"]
for i, m in enumerate(msgs):
    tcs = [(t["name"], t["args"]) for t in getattr(m, "tool_calls", []) or []]
    print(i, type(m).__name__, tcs, "|", (m.content or "")[:60].replace("\n", " "))