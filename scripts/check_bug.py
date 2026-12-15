"""看一轮对话：默认简洁视图；加 --raw 打印节点更新与消息原始字段。"""
# python scripts\check_bug.py "我要退款，订单 A1004"          # 简洁
# python scripts\check_bug.py --raw "我要退款，订单 A1004"    # 原始内部信息
import sys
import uuid

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from rich import print as rprint
from rich.rule import Rule

from app.graph.build import build_graph


def show_message(index: int, message) -> None:
    if isinstance(message, HumanMessage):
        role = "用户"
    elif isinstance(message, ToolMessage):
        role = f"工具({message.name})"
    elif isinstance(message, AIMessage):
        role = "模型"
    else:
        role = type(message).__name__

    line = f"[{index:02d}] {role}"
    if isinstance(message, AIMessage) and message.tool_calls:
        line += f" → 调用 {[call['name'] for call in message.tool_calls]}"
    elif isinstance(message, ToolMessage):
        line += f" → 回执 {message.tool_call_id[:8]}"
    rprint(line)
    rprint(f"     {message.content}")
    rprint()


def dump(messages: list, start: int) -> int:
    for index in range(start, len(messages)):
        show_message(index, messages[index])
    return len(messages)


def run_concise(graph, question: str, config: dict) -> None:
    result = graph.invoke({"messages": [HumanMessage(question)]}, config)
    dump(result["messages"], 0)


def run_raw(graph, question: str, config: dict) -> None:
    for chunk in graph.stream(
        {"messages": [HumanMessage(question)]}, config, stream_mode="debug"
    ):
        kind = chunk["type"]
        part = chunk["payload"]

        if kind == "checkpoint":
            rprint(Rule(f"检查点 step={chunk['step']}"))
            rprint({
                "next": part["next"],
                "intent": part["values"].get("intent"),
            })

        elif kind == "task":
            rprint(Rule(f"节点 {part['name']} 开始"))
            rprint({
                "triggers": part["triggers"],
                "input": part["input"],
            })

        elif kind == "task_result":
            rprint(Rule(f"节点 {part['name']} 结束"))
            rprint({
                "result": part["result"],
                "interrupts": part["interrupts"],
            })

    state = graph.get_state(config)
    rprint(Rule("状态摘要"))
    rprint({"intent": state.values.get("intent"), "next": state.next})
    rprint(Rule("全部消息（原始字段）"))
    for index, message in enumerate(state.values["messages"]):
        rprint(f"[bold]{index:02d}[/bold] {type(message).__name__}")
        rprint(message.model_dump())


def main() -> None:
    raw = "--raw" in sys.argv
    words = [word for word in sys.argv[1:] if not word.startswith("--")]

    graph = build_graph()
    rprint(graph.get_graph().draw_ascii())

    question = " ".join(words) or input("问题：")
    thread_id = f"ask-{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}
    rprint(Rule(f"thread_id = {thread_id}"))

    if raw:
        run_raw(graph, question, config)
    else:
        run_concise(graph, question, config)


if __name__ == "__main__":
    main()