from app.normalize import is_arabic, normalize


def same(a, b):
    assert normalize(a) == normalize(b), (normalize(a), normalize(b))


def test_spelling_variants():
    same("مسؤل", "مسؤول")
    same("اجرا", "إجراء")
    same("هذة", "هذه")
    same("الاجهزه", "الأجهزة")
    same("ديناراً", "دينارا")
    same("المـشـتـريـات", "المشتريات")


def test_arabic_digits():
    same("٣٬٠٠٠", "3,000")


def test_glued_tokens():
    assert normalize("45دينارًا") == "45 دينارا"
    assert normalize("الـ deadlineللتسليم") == "ال deadline للتسليم"


def test_language():
    assert is_arabic("قديش بقدر رئيس القسم يوافق؟")
    assert not is_arabic("lab equipment tender winner")
