# ai-service/tests/test_quality.py
"""From the ai-service folder: python -m pytest tests/test_quality.py"""
from ingest import quality


def pages(*confs):
    return [{"page": i, "ocr_conf": c} for i, c in enumerate(confs, start=1)]


def chunks(*page_numbers):
    return [{"chunk_index": i, "page": p, "text": f"t{i}", "ocr_conf": None}
            for i, p in enumerate(page_numbers)]


def test_only_pages_read_under_the_minimum_are_unreadable():
    assert quality.unreadable_pages(pages(None, 49.9, 50.0, 90, 33.7)) == [2, 5]
    assert quality.unreadable_pages(pages(60, 61), minimum=70) == [1, 2]
    assert quality.unreadable_pages(pages(None, None)) == []      # typed text has no confidence


def test_chunks_of_bad_pages_go_and_the_rest_are_numbered_again():
    kept, bad = quality.drop_unreadable(pages(90, 33, 80), chunks(1, 1, 2, 3, 3))
    assert bad == [2]
    assert [(c["page"], c["chunk_index"]) for c in kept] == [(1, 0), (1, 1), (3, 2), (3, 3)]


def test_a_good_document_is_returned_as_it_is():
    original = chunks(1, 1)
    kept, bad = quality.drop_unreadable(pages(90), original)
    assert kept is original and bad == []


def test_a_document_with_no_readable_page_has_no_chunks():
    kept, bad = quality.drop_unreadable(pages(20, 30), chunks(1, 2))
    assert kept == [] and bad == [1, 2]
