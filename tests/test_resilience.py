import app.graph.nodes as nodes
from langchain_core.messages import HumanMessage


class _Boom:
    def invoke(self, *args, **kwargs):
        raise RuntimeError("boom")


def test_reply_falls_back_when_llm_raises(monkeypatch):
    monkeypatch.setattr(nodes, "llm_with_tools", _Boom())
    out = nodes.reply({"messages": [HumanMessage("你好")], "intent": "chitchat"})
    assert "稍后再试" in out["messages"][-1].content


def test_classify_falls_back_to_unknown(monkeypatch):
    monkeypatch.setattr(nodes, "llm_router", _Boom())
    out = nodes.classify({"messages": [HumanMessage("你好")]})
    assert out["intent"] == "unknown"