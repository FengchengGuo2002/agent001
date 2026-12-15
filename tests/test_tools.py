from app.tools.order import get_order, track_logistics
from app.tools.registry import TOOLS_BY_NAME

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
        "prepare_ticket",
        "request_human"
    }