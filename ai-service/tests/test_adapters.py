"""From the ai-service folder: python -m pytest tests/test_adapters.py

The fields the PostgreSQL tables need: reply_status / due_date and the filing payload.
"""
from ingest.adapters import filing_payload, followup_fields, is_new_upload, load_rules

UPLOAD = "/SharedFolders/_PendingReview/EmployeeUpload_2026-12"


def pages(text, conf=None):
    return [{"page": 1, "text": text, "ocr_conf": conf}]


def test_incoming_letter_with_a_request_and_a_date():
    rec = {"direction": "incoming", "title": "كتاب", "doc_date": "2026-09-01"}
    fields = followup_fields(rec, pages("نرجو التكرم بالرد قبل 2026-10-15 لاستكمال الإجراءات."))
    assert fields == {"reply_status": "pending", "due_date": "2026-10-15"}


def test_a_period_counts_from_the_date_of_the_letter():
    rec = {"direction": "incoming", "title": "مطالبة", "doc_date": "2026-10-28"}
    fields = followup_fields(rec, pages("نرجو صرف المطالبة خلال 30 يوماً من تاريخه."))
    assert fields == {"reply_status": "pending", "due_date": "2026-11-27"}


def test_incoming_letter_that_asks_nothing_is_not_required():
    rec = {"direction": "incoming", "title": "شكر", "doc_date": "2026-09-01"}
    assert followup_fields(rec, pages("شكراً لكم على تعاونكم المثمر.", 90)) == {
        "reply_status": "not_required"}


def test_a_bad_scan_cannot_show_that_nothing_was_asked():
    rec = {"direction": "incoming", "title": "كتاب", "doc_date": "2026-09-01"}
    assert followup_fields(rec, pages("xx ٠٠ ااا", 34)) == {}   # unknown: the status stays empty


def test_a_bad_scan_still_shows_a_request_written_in_the_title():
    rec = {"direction": "incoming", "title": "طلب تدريب عملي", "doc_date": "2026-09-01"}
    assert followup_fields(rec, pages("xx ٠٠ ااا", 34)) == {"reply_status": "pending"}


def test_outgoing_letters_need_an_explicit_request_for_a_reply():
    rec = {"direction": "outgoing", "title": "كتاب"}
    assert followup_fields(rec, pages("نرجو الرد على كتابنا قبل 2026-06-20."))["reply_status"] == "pending"
    assert followup_fields(rec, pages("نرفق لكم نسخة من الاتفاقية.", 95)) == {
        "reply_status": "not_required"}


def test_a_replied_letter_stays_replied():
    rec = {"direction": "incoming", "title": "كتاب", "reply_status": "replied"}
    assert followup_fields(rec, pages("نرجو الرد."))["reply_status"] == "replied"


def test_documents_that_are_not_letters_are_left_alone():
    assert followup_fields({"title": "محضر"}, pages("نرجو الرد قبل 2026-10-15")) == {}


def test_a_due_date_already_in_the_record_is_kept():
    rec = {"direction": "incoming", "title": "كتاب", "due_date": "2026-01-01"}
    assert "due_date" not in followup_fields(rec, pages("نرجو الرد قبل 2026-10-15"))


def test_only_new_uploads_get_a_filing_suggestion():
    assert is_new_upload({"folder_path": UPLOAD})
    assert not is_new_upload({"folder_path": "/SharedFolders/Training/Reports"})
    assert not is_new_upload({})
    assert filing_payload({"title": "تقرير تدريب", "folder_path": "/DIWAN/Incoming"}, "تقرير تدريب") is None


def test_a_training_report_goes_to_the_training_reports_folder():
    rec = {"title": "تقرير برنامج الميكاترونكس: الدفعة 3", "folder_path": UPLOAD}
    payload = filing_payload(rec, "تقرير تدريب للدفعة الثالثة", load_rules())
    assert payload["suggestedFolder"] == "/SharedFolders/Training/Reports"
    assert payload["owner"] == "مدير التدريب"
    assert payload["tags"] == ["تدريب", "تقرير"]
    assert payload["confidence"] == 0.9                    # two keywords found
    assert payload["suggestedDepartment"] == "التدريب" and payload["suggestedLevel"] == 1
    assert payload["reason"] == "قاعدة من دليل التصنيف: تقرير تدريب"   # no document is named


def test_no_rule_no_suggestion_and_min_matches_is_respected():
    rec = {"title": "ملاحظات عامة", "folder_path": UPLOAD}
    assert filing_payload(rec, "نص لا يخص أي قاعدة", load_rules()) is None
    rules = [{"name": "D77: x", "keywords": ["عطاء", "ترسية"], "min_matches": 2,
              "folder": "A/B", "owner": "o"}]
    assert filing_payload({"title": "عطاء", "folder_path": UPLOAD}, "", rules) is None
    assert filing_payload({"title": "عطاء", "folder_path": UPLOAD}, "ترسية", rules)["suggestedFolder"] == "/A/B"


def test_every_rule_of_the_guide_has_tags():
    assert all(rule.get("tags") for rule in load_rules())
