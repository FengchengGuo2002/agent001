"""工单存储层测试：不碰模型，直接锁住幂等和审计。"""
import pytest
import sqlite3
from app.data import tickets
from app.data.tickets import count_events, create_ticket, get_ticket, list_tickets
from app.data.tickets import update_ticket_status

@pytest.fixture
def db(tmp_path, monkeypatch):
    """每个测试一个独立库文件；被测代码不需要知道路径。"""
    path = tmp_path / "tickets.db"
    monkeypatch.setattr(tickets, "DB_PATH", path)
    return path


def test_create_ticket_writes_row(db):
    ticket_id, created = create_ticket("k1", "u01", "refund", "退款没到账")

    assert created is True
    assert ticket_id.startswith("T")
    assert get_ticket(ticket_id)["summary"] == "退款没到账"
    assert count_events(ticket_id) == 1


def test_same_key_returns_same_ticket(db):
    first_id, first_created = create_ticket("k1", "u01", "refund", "退款没到账")
    second_id, second_created = create_ticket("k1", "u01", "refund", "退款没到账")

    assert first_created is True
    assert second_created is False
    assert second_id == first_id
    # created + duplicate_ignored 两条审计
    assert count_events(first_id) == 2


def test_different_keys_create_two_tickets(db):
    id_a, _ = create_ticket("k1", "u01", "refund", "退款没到账")
    id_b, _ = create_ticket("k2", "u01", "logistics", "物流三天没动")

    assert id_a != id_b
    assert get_ticket(id_b)["category"] == "logistics"


def test_get_missing_ticket_returns_none(db):
    assert get_ticket("T00000000") is None


def test_status_defaults_to_open(db):
    ticket_id, _ = create_ticket("k1", "u01", "refund", "退款没到账")

    assert get_ticket(ticket_id)["status"] == "open"


def test_list_tickets_newest_first(db):
    first_id, _ = create_ticket("k1", "u01", "refund", "退款没到账")
    second_id, _ = create_ticket("k2", "u02", "logistics", "物流没动")

    assert [item["ticket_id"] for item in list_tickets()] == [second_id, first_id]


def test_duplicate_does_not_insert_second_row(db):
    create_ticket("k1", "u01", "refund", "退款没到账")
    create_ticket("k1", "u01", "refund", "退款没到账")

    with sqlite3.connect(db) as conn:
        count = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
    assert count == 1


def test_status_transitions_and_log(db):
    ticket_id, _ = create_ticket("k1", "u01", "refund", "退款没到账")

    update_ticket_status(ticket_id, "processing")
    update_ticket_status(ticket_id, "processing")
    assert get_ticket(ticket_id)["status"] == "processing"
    assert count_events(ticket_id) == 2

    update_ticket_status(ticket_id, "closed")
    assert get_ticket(ticket_id)["status"] == "closed"
    assert count_events(ticket_id) == 3


def test_ticket_dicts_hide_idempotency_key(db):
    ticket_id, _ = create_ticket("k1", "u01", "refund", "退款没到账")

    assert "idempotency_key" not in get_ticket(ticket_id)
    assert "idempotency_key" not in list_tickets()[0]