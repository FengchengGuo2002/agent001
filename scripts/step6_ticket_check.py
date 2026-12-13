"""I6 工单闭环检查：挂起 → 确认建单 → 幂等 → 取消 → 普通问题不挂起。

运行：python scripts/step6_ticket_check.py
每次运行生成新的线程前缀，避免历史残留干扰判断。
"""
import re
from uuid import uuid4
from rich import print as rprint

from langchain_core.messages import HumanMessage, AIMessage
from langgraph.types import Command

from app.data.tickets import count_events, create_ticket, get_ticket
from app.graph.build import build_graph

graph = build_graph()

# 刻意不含"投诉/赔偿/转人工"：否则会被 detect_handoff 抢先，走不到建单确认
ASK = "我要退款，订单 A1004，东西有质量问题，帮我处理一下"

run_id = uuid4().hex[:8]
passed = 0
ticket_id = None

# ---------- S1：确认前必须挂起 ----------
print("\n=== S1 确认前挂起 ===")
confirm_cfg = {"configurable": {"thread_id": f"t6-confirm-{run_id}"}}
first = graph.invoke({"messages": [HumanMessage(ASK)]}, confirm_cfg)
if "__interrupt__" not in first:
    print("失败：没有挂起，后面的场景依赖它，直接结束")
    rprint(first)
    raise SystemExit

payload = first["__interrupt__"][0].value
print("挂起问题：", payload["question"])
print("分类：", payload["category"])
passed += 1

# ---------- S2：确认后建单，单号可读、审计一条 ----------
print("\n=== S2 确认后建单 ===")
done = graph.invoke(Command(resume=True), confirm_cfg)
reply = str(done["messages"][-1].content)
print("回复：", reply)

found = re.search(r"T[0-9A-F]{8}", reply)
if not found:
    print("失败：回复里没有单号")
else:
    ticket_id = found.group(0)
    row = get_ticket(ticket_id)
    events = count_events(ticket_id)
    print("库里的单：", row)
    print("审计事件数：", events)
    if row and events == 1:
        passed += 1
    else:
        print("失败：工单不存在或审计事件不是 1 条")

# ---------- S3：同一幂等键再提交，必须返回原单号 ----------
print("\n=== S3 幂等：重复提交返回原单 ===")
if ticket_id is None:
    print("跳过：S2 没有拿到单号")
else:
    row = get_ticket(ticket_id)
    same_id, created = create_ticket(
        row["idempotency_key"],
        row["thread_id"],
        row["category"],
        row["summary"],
    )
    events = count_events(ticket_id)
    print("返回单号：", same_id, "| created =", created)
    print("审计事件数：", events)
    # 第二次走 duplicate_ignored，会多记一条事件，所以是 2
    if same_id == ticket_id and created is False and events == 2:
        passed += 1
    else:
        print("失败：没有命中幂等")

# ---------- S4：取消后不建单 ----------
# ---------- S4：取消后不建单 ----------
print("\n=== S4 取消不建单 ===")
cancel_cfg = {"configurable": {"thread_id": f"t6-cancel-{run_id}"}}
graph.update_state(
    cancel_cfg,
    {"messages": [AIMessage(content="", tool_calls=[{
        "name": "prepare_ticket",
        "args": {"category": "refund", "summary": "测试：取消建单"},
        "id": "call_cancel_demo",
    }])]},
    as_node="reply",
)
pending = graph.invoke(None, cancel_cfg)
if "__interrupt__" not in pending:
    print("失败：取消场景没有挂起")
    print(pending)
else:
    reply = str(graph.invoke(Command(resume=False), cancel_cfg)["messages"][-1].content)
    print("回复：", reply)
    if "已取消" in reply and not re.search(r"T[0-9A-F]{8}", reply):
        passed += 1
    else:
        print("失败：取消后不该出现单号")

# ---------- S5：普通问题不挂起 ----------
print("\n=== S5 普通问题不挂起 ===")
normal_cfg = {"configurable": {"thread_id": f"t6-normal-{run_id}"}}
normal = graph.invoke({"messages": [HumanMessage("你们几点下班")]}, normal_cfg)
if "__interrupt__" in normal:
    print("失败：普通问题不该挂起")
    print(normal)
else:
    print("回复：", str(normal["messages"][-1].content))
    passed += 1

print(f"\n{passed}/5 通过")