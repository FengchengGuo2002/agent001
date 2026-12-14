from app.graph.nodes import _not_provided


def test_rejects_invented_id():
    assert _not_provided({"order_id": "A1001"}, "帮我查下 A9999") == ["A1001"]


def test_accepts_id_from_text():
    assert _not_provided({"order_id": "A1001"}, "A1001 到哪了") == []
