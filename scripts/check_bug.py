"""看一轮对话：默认简洁视图；加 --raw 打印节点更新与消息原始字段。"""
# python scripts\check_bug.py "我要退款，订单 A1004"          # 简洁
# python scripts\check_bug.py --raw "我要退款，订单 A1004"    # 原始内部信息
import sys
import uuid

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command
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


def ask_resume(value) -> Command:
    if "question" in value:
        answer = input("确认提交？(y/n)：").strip().lower() in {"y", "yes", "是"}
    else:
        answer = input("人工回复：")
    return Command(resume=answer)


def run_concise(graph, question: str, config: dict) -> None:
    result = graph.invoke({"messages": [HumanMessage(question)]}, config)
    printed = dump(result["messages"], 0)

    while "__interrupt__" in result:
        value = result["__interrupt__"][0].value
        rprint(Rule("挂起"))
        rprint(value)
        result = graph.invoke(ask_resume(value), config)
        printed = dump(result["messages"], printed)


def run_raw(graph, question: str, config: dict) -> None:
    payload = {"messages": [HumanMessage(question)]}
    while True:
        for chunk in graph.stream(payload, config, stream_mode="debug"):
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

        value = None
        for task in state.tasks:
            for item in task.interrupts:
                value = item.value
                rprint(Rule("挂起 payload"))
                rprint(value)
        if value is None:
            break
        payload = ask_resume(value)

    state = graph.get_state(config)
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