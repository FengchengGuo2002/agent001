from app.data.handoff import HandoffDecision, detect_handoff


def test_explicit_request():
    decision = detect_handoff(intent="order_status", user_text="我要转人工", tool_outputs=[])
    assert decision == HandoffDecision(needed=True, reason="explicit")


def test_compensation_demand():
    decision = detect_handoff(intent="pre_sales", user_text="我要投诉你们", tool_outputs=[])
    assert decision.reason == "compensation"


def test_policy_overdue():
    # 真实输出片段，来自 policies.py 第 35 行
    tool_outputs = ["订单A1003｜签收于2026-12-04 16:40｜距签收8天\n已超出无理由退货窗口（7天）"]
    decision = detect_handoff(intent="after_sales", user_text="A1003 能退货吗", tool_outputs=tool_outputs)
    assert decision.reason == "policy_overdue"


def test_normal_question_is_not_handoff():
    decision = detect_handoff(intent="pre_sales", user_text="这个有优惠吗", tool_outputs=[])
    assert decision == HandoffDecision(needed=False, reason="")


def test_empty_text_is_not_handoff():
    assert detect_handoff(None, "", []).needed is False


def test_compensation_without_intent():
    decision = detect_handoff(intent=None, user_text="你们得赔偿我", tool_outputs=[])
    assert decision.reason == "compensation"