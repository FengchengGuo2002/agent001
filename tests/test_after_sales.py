from datetime import date

from app.data.policies import judge_after_sales


def test_in_window():
    assert "在无理由退货窗口内" in judge_after_sales("A1004", date(2026, 12, 12))


def test_overdue_but_quality_window():
    text = judge_after_sales("A1003", date(2026, 12, 12))
    assert "已超出无理由退货窗口" in text
    assert "质量问题仍在窗口内" in text


def test_not_delivered():
    assert "尚未签收" in judge_after_sales("A1001", date(2026, 12, 12))


def test_unknown_order():
    assert "没有查询到" in judge_after_sales("A9999", date(2026, 12, 12))


def test_last_day_of_window():
    assert "在无理由退货窗口内" in judge_after_sales("A1004", date(2026, 12, 17))


def test_day_after_window():
    assert "已超出无理由退货窗口" in judge_after_sales("A1004", date(2026, 12, 18))