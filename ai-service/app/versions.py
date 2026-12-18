"""Use case 01: "what is the latest APPROVED procedure for X?"

The API returns every version of a document that THIS user may read (same version_group, newest first),
so a newer draft is only mentioned to someone allowed to see it. No LLM: the answer comes from metadata.
"""
import re

from .normalize import normalize

# Only explicit "latest / current" wording: "approved suppliers" must not turn into a versions question.
_LATEST = re.compile(r"(\bاخر\b|احدث|الحالي|الساري|النافذ|\blatest\b|\bnewest\b|\bcurrent\b|in force)")


def is_version_question(question: str) -> bool:
    return bool(_LATEST.search(normalize(question)))


def _key(d: dict) -> tuple:
    label = d.get("versionLabel") or ""
    num = int(re.sub(r"\D", "", label) or 0)
    return (d.get("docDate") or "", num)


def pick(versions: list[dict]) -> tuple[dict | None, list[dict]]:
    """(latest approved version, newer versions that are not approved yet, e.g. drafts)."""
    ordered = sorted(versions, key=_key, reverse=True)
    approved = next((v for v in ordered if v.get("status") == "approved"), None)
    if approved is None:
        return None, []
    newer = [v for v in ordered if _key(v) > _key(approved) and v.get("status") != "approved"]
    return approved, newer
