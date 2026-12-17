from app.grounding import check

SRC = ["يحق لرئيس القسم الموافقة على مشتريات حتى 3,000 دينار أردني. تاريخ الاعتماد: 2026-03-01."]


def test_ok_with_arabic_digits():
    assert check("الحد ٣٬٠٠٠ دينار [1]", SRC)["ok"]


def test_fake_citation():
    r = check("الحد 3,000 دينار [3]", SRC)
    assert not r["ok"] and r["fake_citations"] == [3]


def test_invented_number():
    r = check("الحد 5,000 دينار [1]", SRC)
    assert not r["ok"] and r["unsupported_numbers"] == ["5,000"]


def test_date_from_source():
    assert check("اعتمد في 2026-03-01 والحد 3,000 [1].", SRC)["ok"]
