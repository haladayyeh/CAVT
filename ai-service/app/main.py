from fastapi import FastAPI, Header, HTTPException

from . import agent, embeddings, llm, rerank
from .schemas import ChatRequest, ChatResponse, EmbedRequest, EmbedResponse

app = FastAPI(title="CAVT AI service")


@app.on_event("startup")
async def warm_up():
    """Load the local model in the background now, not on the first question (measured: 10-11 s)."""
    import asyncio
    asyncio.create_task(llm.warm_up())
    if rerank.enabled():          # the reranker too (CPU, a few seconds), in a thread so the service starts now
        asyncio.create_task(asyncio.to_thread(rerank._load))


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/embed", response_model=EmbedResponse)
def embed(req: EmbedRequest):
    return EmbedResponse(vectors=embeddings.embed(req.texts))


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, authorization: str = Header(...)):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401)
    return await agent.run(req, authorization.removeprefix("Bearer "))
