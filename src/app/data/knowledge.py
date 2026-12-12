"""知识库 mock：商品参数与平台规则。真实项目从商品中心 / 规则库导入。"""

KNOWLEDGE = [
    {
        "id": "K001", "category": "商品", "title": "轻野跑步鞋 材质与尺码",
        "text": "轻野跑步鞋采用透气网面，单只约 240 克。鞋码偏大半码，平时 42 码建议选 41.5 或 42，脚背高建议按平时码。",
        "source": "mock://product/run-shoe",
    },
    {
        "id": "K002", "category": "商品", "title": "轻野跑步鞋 三包与保修",
        "text": "鞋类支持 7 天无理由退货（不影响二次销售）。签收 30 天内出现开胶、断底等质量问题，可申请免费换新；人为损坏不在保修范围。",
        "source": "mock://policy/shoe-warranty",
    },
    {
        "id": "K003", "category": "商品", "title": "纯棉基础 T 恤 材质与尺码",
        "text": "260 克纯棉，水洗后缩水约 2%。尺码偏正，喜欢宽松可大一码。深色首次洗涤建议单独冷水手洗。",
        "source": "mock://product/cotton-tee",
    },
    {
        "id": "K004", "category": "商品", "title": "保温杯 容量与保温时长",
        "text": "500ml 容量，95 度热水装入后，室温 20 度环境下 6 小时不低于 65 度，12 小时不低于 45 度。杯盖可拆洗，不建议放碳酸饮料。",
        "source": "mock://product/thermos",
    },
    {
        "id": "K005", "category": "商品", "title": "蓝牙耳机 续航与连接",
        "text": "蓝牙 5.3，单次续航约 8 小时，配合充电盒总续航约 30 小时。支持双设备连接，切换需在 App 内操作。",
        "source": "mock://product/earbuds",
    },
    {
        "id": "K006", "category": "商品", "title": "双肩背包 容量与承重",
        "text": "20L 容量，可放 15.6 寸笔记本，建议承重不超过 8 公斤。面料防泼水，不防水浸泡。",
        "source": "mock://product/backpack",
    },
    {
        "id": "P001", "category": "平台规则", "title": "优惠券使用规则",
        "text": "店铺满 199 减 20、满 399 减 50，两档不可叠加，单笔订单限用一张。优惠券不找零，退款时按实付金额退回。",
        "source": "mock://rule/coupon",
    },
    {
        "id": "P002", "category": "平台规则", "title": "发货时效",
        "text": "现货商品付款后 48 小时内发货，预售商品以商品页标注为准。法定节假日顺延，发货后物流信息 24 小时内更新。",
        "source": "mock://rule/shipping",
    },
    {
        "id": "P003", "category": "平台规则", "title": "运费与包邮",
        "text": "单笔实付满 99 元包邮，不满 99 元收 8 元运费。新疆、西藏、内蒙古部分地区加收 15 元，具体以下单页为准。",
        "source": "mock://rule/freight",
    },
    {
        "id": "P004", "category": "平台规则", "title": "发票开具",
        "text": "支持电子普通发票，下单时勾选或收货后 30 天内申请，开具后 7 个工作日内发送至预留邮箱。暂不支持纸质专票。",
        "source": "mock://rule/invoice",
    },
]