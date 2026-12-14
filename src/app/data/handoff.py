"""转人工判定：哪些情况必须停下来交给真人。"""

from dataclasses import dataclass

# 要求人工
EXPLICIT_HINTS = ("转人工", "人工客服", "找你们领导", "找经理")
# 要求赔偿
COMPENSATION_HINTS = ("投诉", "赔偿", "补偿", "律师", "12315", "工商", "曝光", "起诉")

@dataclass(frozen=True)
class HandoffDecision:
    needed: bool
    reason: str

# 根据用户的话判断是否需要人工客服，原因是什么
def detect_handoff(intent: str | None, user_text: str, tool_outputs: list[str]) -> HandoffDecision:
    # 说话里明确要去客服
    for h in EXPLICIT_HINTS:
        if h in user_text:
            return HandoffDecision(True, "explicit")
    # 说话里要求赔偿
    for h in COMPENSATION_HINTS:
        if h in user_text:
            return HandoffDecision(True, "compensation")

    # 用户要求售后但是过了无理由退货时间
    for tool_output in tool_outputs:
        if intent == "after_sales" and "已超出无理由退货窗口" in tool_output:
            return HandoffDecision(True, "policy_overdue")

    return HandoffDecision(False, "")
