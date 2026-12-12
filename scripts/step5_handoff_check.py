from uuid import uuid4
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from app.graph.build import build_graph

graph = build_graph()
run_id = uuid4().hex[:8]

# 1. 投诉 → 应挂起
cfg = {"configurable": {"thread_id": f"handoff-{run_id}"}}
suspended = graph.invoke({"messages": [HumanMessage("我要投诉你们，东西有质量问题")]}, cfg)
print("挂起：", suspended.get("__interrupt__"))

# 2. 人工回填 → 应从断点继续
resumed = graph.invoke(
    Command(resume="您好，我是人工客服小李，已为您登记，24 小时内会有专员联系您。"),
    cfg,
)
print("恢复后：", resumed["messages"][-1].content)

# 3. 普通问题 → 不应挂起
normal = graph.invoke(
    {"messages": [HumanMessage("这个有优惠吗")]},
    {"configurable": {"thread_id": f"normal-{run_id}"}},
)
print("正常：", normal["messages"][-1].content[:100])