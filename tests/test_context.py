from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.graph.context import window_messages


def _turn(text: str) -> list:
    return [HumanMessage(content=text), AIMessage(content=f"答{text}")]


def test_keeps_last_turns_only():
    messages = _turn("一") + _turn("二") + _turn("三") + _turn("四")
    window = window_messages(messages, max_turns=2)
    assert len(window) == 4
    assert isinstance(window[0], HumanMessage)
    assert window[0].content == "三"


def test_short_history_untouched():
    messages = _turn("一")
    assert window_messages(messages) == messages


def test_never_starts_with_tool_message():
    messages = [
        HumanMessage(content="查 A1001"),
        AIMessage(content="", tool_calls=[{"name": "get_order", "args": {"order_id": "A1001"}, "id": "t1"}]),
        ToolMessage(content="已发货", tool_call_id="t1"),
        AIMessage(content="已发货"),
        HumanMessage(content="谢谢"),
    ]
    window = window_messages(messages, max_turns=1, max_chars=10)
    assert not window or not isinstance(window[0], ToolMessage)