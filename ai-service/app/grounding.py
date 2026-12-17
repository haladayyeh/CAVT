"""Grounding check after the LLM answers: every citation and every number must come from the sources.

Citations use the agent's style: [1], [2] ... (index of the source passage, 1-based).
"""
import re

from .normalize import normalize

_CITE = re.compile(r"\[(\d+)\]")
_NUM = re.compile(r"\d[\d,]*\d|\d")


def check(answer: str, sources: list[str]) -> dict:
    cited = {int(n) for n in _CITE.findall(answer)}
    fake = sorted(n for n in cited if n < 1 or n > len(sources))         # cites a source we never sent
    body = _CITE.sub(" ", answer)                                         # [1] is not a number in the answer
    text = " ".join(normalize(s) for s in sources)
    unsupported = [n for n in _NUM.findall(normalize(body)) if len(n) > 1 and n not in text]
    return {"ok": not fake and not unsupported, "fake_citations": fake,
            "unsupported_numbers": unsupported, "cited": sorted(cited)}
