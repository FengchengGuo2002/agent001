from app.rag.retriever import search


def test_hits_shoe_warranty():
    assert search("运动鞋保修多久")[0].doc_id == "K002"


def test_hits_coupon_rule():
    assert search("优惠券可以叠加吗")[0].doc_id == "P001"


def test_hits_thermos():
    assert search("保温杯能保温几个小时")[0].doc_id == "K004"


def test_no_match_returns_empty():
    assert search("量子力学是什么") == []


def test_number_unit_not_collide():
    assert sorted(hit.doc_id for hit in search("30 天")) == ["K002", "P004"]
    assert sorted(hit.doc_id for hit in search("30 小时")) == ["K005"]


def test_k_limits_results():
    assert len(search("支持", k=1)) == 1
    assert len(search("支持")) == 3