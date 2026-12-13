"""发送给模型前的上下文窗口：只裁发送的那一份，state 里保留全量。"""
from langchain_core.messages import AnyMessage, HumanMessage, ToolMessage

MAX_TURNS = 6
MAX_CHARS = 8000


def window_messages(
    messages: list[AnyMessage],
    max_turns: int = MAX_TURNS,
    max_chars: int = MAX_CHARS,
) -> list[AnyMessage]:
    """保留最近 max_turns 轮，且不切断 tool_calls 与 ToolMessage 的配对。"""
    start = 0
    turns = 0
    # 对话轮次
    for index in range(len(messages) - 1, -1, -1):
        if isinstance(messages[index], HumanMessage):
            turns += 1
            if turns == max_turns:
                start = index
                break
    window = messages[start:]

    total = 0
    cut = 0
    for index in range(len(window) - 1, -1, -1):
        total += len(str(window[index].content))
        if total > max_chars:
            cut = index + 1
            break
    window = window[cut:]

    for index, message in enumerate(window):
        if isinstance(message, HumanMessage):
            window = window[index:]
            break
    while window and isinstance(window[0], ToolMessage):
        window = window[1:]
    return window