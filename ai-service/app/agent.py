"""The agent. AI team owns this file.

Day-1 baseline (works end-to-end): search -> grounded answer with citations -> flags.
TODO (AI team):
  - real tool-calling loop (search / versions / followups / propose_action) driven by the LLM
  - conflict detection between sources, version reasoning ("latest approved")
  - filing suggestion from the documentation guide -> propose_action("file_document", ...)
  - answer in the user's language (Arabic question -> Arabic answer)
"""
from . import config, embeddings, llm
from .api_client import ApiTools
from .schemas import ChatRequest, ChatResponse, Citation

SYSTEM_PROMPT = """You are CAVT's AI Documentation Officer.
Answer ONLY from the numbered sources below. Cite every fact as [n].
If the sources do not contain the answer, say so clearly. Never guess.
If sources contradict each other, show both and say they conflict.
Prefer approved documents; mention when a source is draft or superseded.
Reply in the same language as the question (Arabic or English)."""


async def run(req: ChatRequest, user_jwt: str) -> ChatResponse:
    tools = ApiTools(user_jwt)
    try:
        query_vec = embeddings.embed([req.message])[0]
        hits = await tools.search(req.message, embedding=query_vec, top_k=8)
    finally:
        await tools.aclose()

    if not hits:
        return ChatResponse(
            answer="I could not find any document you have access to that answers this question.",
            flags=["no_evidence"])

    flags: set[str] = set()
    if any(h["status"] in ("superseded", "draft") for h in hits):
        flags.add("superseded_source")
    if any(h.get("ocrConfidence") is not None and h["ocrConfidence"] < config.LOW_OCR_CONFIDENCE for h in hits):
        flags.add("low_ocr_confidence")

    sources = "\n\n".join(
        f"[{i + 1}] {h['title']} (status: {h['status']}, date: {h.get('docDate')}, page: {h.get('page')})\n{h['text']}"
        for i, h in enumerate(hits))
    messages = [*({"role": t.role, "content": t.content} for t in req.history),
                {"role": "user", "content": f"Sources:\n{sources}\n\nQuestion: {req.message}"}]

    answer = await llm.complete(SYSTEM_PROMPT, messages)
    if answer is None:  # no LLM configured yet: return the best passages so the pipeline still works
        answer = "Top matching passages (LLM not configured):\n\n" + "\n\n".join(
            f"[{i + 1}] {h['text'][:300]}" for i, h in enumerate(hits[:3]))

    citations = [Citation(documentId=h["documentId"], title=h["title"], chunkId=h["chunkId"],
                          page=h.get("page"), snippet=h["text"][:200], status=h["status"]) for h in hits]
    return ChatResponse(answer=answer, citations=citations, flags=sorted(flags))
