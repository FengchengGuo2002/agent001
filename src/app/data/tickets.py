"""工单存储层。

职责边界：这里只负责“把一张单写进去、按单号读出来”，
这样幂等和审计可以用单元测试锁死，不需要调用模型。
"""
from contextlib import contextmanager
import sqlite3
from datetime import datetime
from uuid import uuid4

import os
from pathlib import Path

from app.paths import PROJECT_ROOT

# DB_PATH = PROJECT_ROOT / "tickets.db"
DB_PATH = Path(os.environ.get("GFC_TICKETS_DB", PROJECT_ROOT / "tickets.db"))

# 两张表：tickets 存“当前状态”，ticket_events 存“不可变日志”
# IF NOT EXISTS 让建表语句可以每次连接都执行，不需要单独的初始化步骤
SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    -- 对外单号：T + 8 位十六进制。不用自增，避免泄露单量、迁移撞号
    ticket_id TEXT PRIMARY KEY,
    -- 幂等键：同一次请求重复提交必须得到同一个键
    -- NOT NULL 防止漏传（漏了每次都能插成功，幂等静默失效）
    -- UNIQUE 是幂等的硬保障：并发请求同时到达时，第二条会被数据库拒绝
    idempotency_key TEXT NOT NULL UNIQUE,
    -- 来源会话，用来追溯“哪次对话提的”，也是按用户查单的入口
    thread_id TEXT NOT NULL,
    -- 工单分类（退款/物流/质量），分派和统计用；取值范围由工具层校验
    category TEXT NOT NULL,
    -- 给人工客服看的一句话摘要，不存原始对话
    summary TEXT NOT NULL,
    -- 状态机 open → processing → closed；默认 open 表示“新建即待处理”
    status TEXT NOT NULL DEFAULT 'open',
    -- 定长文本存时间：字典序即时间序，能直接排序比较
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ticket_events (
    -- INTEGER PRIMARY KEY 就是 rowid 别名，插入最快
    -- AUTOINCREMENT 保证删除后号码不复用，审计序号不该被回收
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    -- 关联的单号；事件表只追加，不更新
    ticket_id TEXT NOT NULL,
    -- 发生了什么：created / duplicate_ignored，将来还有 status_changed
    action TEXT NOT NULL,
    -- 附加上下文，例如 key=... 便于排查“为什么判定为重复”
    detail TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ticket_events_ticket
    ON ticket_events(ticket_id);
"""


@contextmanager
def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _now() -> str:
    # 固定格式的本地时间；格式化目标是“可排序、可读”，不追求时区完整
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _log(conn: sqlite3.Connection, ticket_id: str, action: str, detail: str) -> None:
    # 审计写入：只 INSERT，不 UPDATE，保证事件不可变
    conn.execute(
        "INSERT INTO ticket_events (ticket_id, action, detail, created_at) VALUES (?, ?, ?, ?)",
        (ticket_id, action, detail, _now()),
    )


def create_ticket(
    idempotency_key: str,
    thread_id: str,
    category: str,
    summary: str,
) -> tuple[str, bool]:
    """建单；幂等键已存在时返回原单号。"""

    with _connect() as conn:
        existed = conn.execute(
            "SELECT ticket_id FROM tickets WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
        if existed:
            _log(conn, existed[0], "duplicate_ignored", f"key={idempotency_key}")
            return existed[0], False

        ticket_id = f"T{uuid4().hex[:8].upper()}"
        conn.execute(
            "INSERT INTO tickets (ticket_id, idempotency_key, thread_id, category, summary, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (ticket_id, idempotency_key, thread_id, category, summary, _now()),
        )
        _log(conn, ticket_id, "created", f"key={idempotency_key}")
        return ticket_id, True


_TICKET_COLUMNS = (
    "ticket_id", "thread_id",
    "category", "summary", "status", "created_at",
)


def get_ticket(ticket_id: str) -> dict | None:
    """按单号读一张单；不存在返回 None。"""
    with _connect() as conn:
        row = conn.execute(
            f"SELECT {', '.join(_TICKET_COLUMNS)} FROM tickets WHERE ticket_id = ?",
            (ticket_id,),
        ).fetchone()
    return dict(zip(_TICKET_COLUMNS, row)) if row else None


def list_tickets() -> list[dict]:
    """按创建时间倒序列出全部工单（同一秒内按写入顺序倒序）。"""
    with _connect() as conn:
        rows = conn.execute(
            f"SELECT {', '.join(_TICKET_COLUMNS)} FROM tickets ORDER BY created_at DESC, rowid DESC"
        ).fetchall()
    return [dict(zip(_TICKET_COLUMNS, row)) for row in rows]


def count_events(ticket_id: str) -> int:
    """某张单的审计事件数，测试用它验证 created / duplicate_ignored 都落库了。"""
    with _connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM ticket_events WHERE ticket_id = ?", (ticket_id,)
        ).fetchone()
    return row[0]

def get_ticket_by_thread(thread_id: str) -> dict | None:
    """按会话 ID 查最新一张工单；没有返回 None。"""
    with _connect() as conn:
        row = conn.execute(
            f"SELECT {', '.join(_TICKET_COLUMNS)} FROM tickets "
            "WHERE thread_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
            (thread_id,),
        ).fetchone()
    return dict(zip(_TICKET_COLUMNS, row)) if row else None


def update_ticket_status(ticket_id: str, status: str) -> None:
    """更新工单状态，并写一条 status_changed 审计事件。"""
    with _connect() as conn:
        row = conn.execute(
            "SELECT status FROM tickets WHERE ticket_id = ?", (ticket_id,)
        ).fetchone()
        if row is None or row[0] == status:
            return
        conn.execute(
            "UPDATE tickets SET status = ? WHERE ticket_id = ?",
            (status, ticket_id),
        )
        _log(conn, ticket_id, "status_changed", f"status={status}")