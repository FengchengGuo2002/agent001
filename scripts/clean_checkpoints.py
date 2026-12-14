import sqlite3
import sys

from langgraph.checkpoint.sqlite import SqliteSaver

from app.paths import PROJECT_ROOT

DB = PROJECT_ROOT / "checkpoints.db"
PREFIXES = (
    "eval-", "t6-", "ask-", "diag-", "as-", "kb-", "dbg-",
    "handoff-", "normal-", "route-", "prompt-", "uid", "fresh",
    "case-", "tag-", "mt-", "both-", "step-", "intent-",
)
def main() -> None:
    dry_run = "--yes" not in sys.argv

    conn = sqlite3.connect(DB, check_same_thread=False)
    saver = SqliteSaver(conn)

    rows = conn.execute(
        "select thread_id, count(*) from checkpoints group by thread_id"
    ).fetchall()
    targets = [tid for tid, _ in rows if tid.startswith(PREFIXES)]

    print(f"线程总数 {len(rows)}，命中前缀规则 {len(targets)}")
    for tid in targets:
        print("  ", tid)

    if dry_run:
        print("\n预演模式，未删除。确认后加参数：")
        print("  python scripts\\clean_checkpoints.py --yes")
        return

    for tid in targets:
        saver.delete_thread(tid)
    conn.commit()
    conn.close()

    # 删除不会自动缩小文件，要合并空闲页
    vacuum = sqlite3.connect(DB)
    vacuum.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    vacuum.execute("VACUUM")
    vacuum.close()

    print(f"\n已删除 {len(targets)} 个线程，数据库已压缩")


if __name__ == "__main__":
    main()