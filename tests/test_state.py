from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.graph.state import tool_outputs, user_text


def test_new_turn_has_no_tool_outputs_yet():
    messages = [
        HumanMessage(content="A1003 能退吗"),
        AIMessage(content="", tool_calls=[{"name": "check_after_sales", "args": {"order_id": "A1003"}, "id": "1"}]),
        ToolMessage(content="已超出无理由退货窗口（7天）", tool_call_id="1"),
        HumanMessage(content="那质量问题呢"),
    ]
    assert tool_outputs({"messages": messages}) == []
    assert user_text({"messages": messages}) == "那质量问题呢"


def test_current_turn_outputs_are_collected():
    messages = [
        HumanMessage(content="那质量问题呢"),
        AIMessage(content="", tool_calls=[{"name": "check_after_sales", "args": {"order_id": "A1003"}, "id": "2"}]),
        ToolMessage(content="质量问题仍在窗口内（30天）", tool_call_id="2"),
    ]
    assert tool_outputs({"messages": messages}) == ["质量问题仍在窗口内（30天）"]