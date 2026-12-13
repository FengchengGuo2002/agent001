from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.graph.build import build_graph

graph = build_graph()
run_id = uuid4().hex[:8]

QUESTIONS = [
    "轻野跑步鞋的鞋码偏大吗",   # 参数命中 K001
    "运费怎么算，满多少包邮",   # 规则命中 P003
    "支持货到付款吗",           # 知识库没有，应说查不到
    "A1001 到哪了",             # 订单查询，不该走检索
]

for i, question in enumerate(QUESTIONS):
    cfg = {"configurable": {"thread_id": f"kb-{i}-{run_id}"}}
    result = graph.invoke({"messages": [HumanMessage(question)]}, cfg)
    messages = result["messages"]

    calls = [
        tool_call["name"]
        for message in messages
        if isinstance(message, AIMessage)
        for tool_call in message.tool_calls
    ]
    tool_texts = [m.content for m in messages if isinstance(m, ToolMessage)]

    print(f"[{i}] {question}")
    print("  intent:", result.get("intent"))
    print("  tools:", calls)
    print("  工具结果:", tool_texts[0][:80].replace("\n", " ") if tool_texts else "-")
    print("  回复:", messages[-1].content[:100].replace("\n", " "))
    print()
