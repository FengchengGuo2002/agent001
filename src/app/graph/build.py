"""
图构建
"""
from langgraph.graph import StateGraph
from langgraph.graph import START, END

# 短期记忆换SqliteSaver
# from langgraph.checkpoint.memory import InMemorySaver
import sqlite3
from langgraph.checkpoint.sqlite import SqliteSaver

from app.paths import PROJECT_ROOT
from app.graph.state import State
from app.graph.nodes import classify, reply, handoff, route, tools, ticket_confirm

# 短期记忆
# checkpoint = InMemorySaver()
# 连接数据库checkpoints.db  sqlite3有self.setup() 有threading.Lock保证check_same_thread=False安全
check_db_connect = sqlite3.connect(PROJECT_ROOT / "checkpoints.db", check_same_thread=False)
checkpoint = SqliteSaver(check_db_connect)


# 图构建
def build_graph():
    # 创建状态图
    builder = StateGraph(State)
    # 添加节点和边
    builder.add_node("classify", classify)
    builder.add_node("reply", reply)
    builder.add_node("handoff", handoff)
    builder.add_node("ticket_confirm", ticket_confirm)
    builder.add_node("tools", tools)
    builder.add_edge(START, "classify")
    builder.add_edge("classify", "reply")
    builder.add_conditional_edges(
        "reply", route, {
            "tools": "tools",
            "handoff": "handoff",
            "ticket_confirm": "ticket_confirm",
            END: END
        }
    )
    builder.add_edge("tools", "reply")
    builder.add_edge("handoff", END)
    builder.add_edge("ticket_confirm", END)
    # 编译图
    graph = builder.compile(checkpointer=checkpoint)
    return graph

# 记忆需要带cfg = {"configurable": {"thread_id": "u01"}}
# graph.invoke({"messages": [HumanMessage("你好，你是谁")]}, cfg)
