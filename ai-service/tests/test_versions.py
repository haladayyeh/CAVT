from app.versions import is_version_question, pick


def test_detects_latest_questions():
    assert is_version_question("شو آخر اجرا معتمد للمشتريات؟")
    assert is_version_question("What is the latest leave policy?")
    assert not is_version_question("قديش بقدر رئيس القسم يوافق؟")
    assert not is_version_question("مين الموردين المعتمدين؟")


def test_pick_ignores_newer_draft_but_reports_it():
    fam = [{"status": "superseded", "versionLabel": "v2", "docDate": "2025-01-10"},
           {"status": "approved", "versionLabel": "v3", "docDate": "2026-03-01"},
           {"status": "draft", "versionLabel": "v4", "docDate": "2026-11-01"}]
    approved, newer = pick(fam)
    assert approved["versionLabel"] == "v3" and [n["versionLabel"] for n in newer] == ["v4"]


def test_no_approved_version():
    assert pick([{"status": "draft", "versionLabel": "v1", "docDate": "2026-01-01"}]) == (None, [])
