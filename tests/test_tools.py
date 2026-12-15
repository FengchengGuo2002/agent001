from app.tools.order import get_order, track_logistics
from app.tools.human import request_human
from app.tools.registry import TOOLS_BY_NAME
from app.data import tickets

def test_get_order_known():
    assert "已发货" in get_order.invoke({"order_id": "A1001"})

def test_get_order_missing():
    assert "没有查询到" in get_order.invoke({"order_id": "a9999"})

def test_track_logistics_known():
    assert "顺丰" in track_logistics.invoke({"order_id": "A1001"})

def test_registry_exposes_all_tools():
    assert set(TOOLS_BY_NAME) == {
        "get_order",
        "track_logistics",
        "check_after_sales",
        "search_knowledge",
        "request_human",
    }


def test_request_human_creates_ticket(tmp_path, monkeypatch):
    monkeypatch.setattr(tickets, "DB_PATH", tmp_path / "tickets.db")

    result = request_human.invoke({}, config={"configurable": {"thread_id": "u-test"}})

    assert "转接人工客服" in result
    rows = tickets.list_tickets()
    assert len(rows) == 1
    assert rows[0]["thread_id"] == "u-test"
    assert rows[0]["category"] == "other"


def test_request_human_reopens_closed_ticket(tmp_path, monkeypatch):
    monkeypatch.setattr(tickets, "DB_PATH", tmp_path / "tickets.db")

    request_human.invoke({}, config={"configurable": {"thread_id": "u-test"}})
    row = tickets.list_tickets()[0]
    tickets.update_ticket_status(row["ticket_id"], "closed")

    request_human.invoke({}, config={"configurable": {"thread_id": "u-test"}})

    rows = tickets.list_tickets()
    assert len(rows) == 1
    assert rows[0]["status"] == "open"