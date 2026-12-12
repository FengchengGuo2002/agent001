"""订单 mock 数据。真实项目里这层换成 SQL，外面看到的形状不变。"""

ORDERS = {
    "A1001": {
        "order_id": "A1001", "status": "已发货",
        "carrier": "顺丰速运", "tracking_no": "SF1234567890",
        "amount": "299.00", "created_at": "2026-12-08 14:20",
        "delivered_at": "—"
    },
    "A1002": {
        "order_id": "A1002", "status": "待付款",
        "carrier": "—", "tracking_no": "—",
        "amount": "1,280.00", "created_at": "2026-12-09 22:05",
        "delivered_at": "—"
    },
    "A1003": {
        "order_id": "A1003", "status": "已签收",
        "carrier": "中通快递", "tracking_no": "ZT9876543210",
        "amount": "58.50", "created_at": "2026-12-02 09:41",
        "delivered_at": "2026-12-04 16:40"
    },
    "A1004": {
        "order_id": "A1004", "status": "已签收",
        "carrier": "中通快递", "tracking_no": "ZT1122334455",
        "amount": "199.00", "created_at": "2026-12-07 10:15",
        "delivered_at": "2026-12-10 15:30",
    },
}