from langchain_core.messages import HumanMessage

from app.graph.build import classify


CASE1 = [
    "你们这个充电宝充满要多久？",
    "A1001 到哪了？",
    "这手机我拆封了还能退吗？",
    "在吗",
    "你们退货政策写的 7 天还是 15 天？",
    "我那个东西怎么弄",
]
CASE2 = [
    "订单 A1001 我拆了能退吗",
    "你们的客服电话多少",
    "你好，我想问下退货"
]

for case in CASE2:
    res = classify({"messages": [HumanMessage(case)]})
    print(f"{res["intent"]} {case}")
