from fastapi import FastAPI, Header, HTTPException

from . import agent, embeddings
from .schemas import ChatRequest, ChatResponse, EmbedRequest, EmbedResponse

app = FastAPI(title="CAVT AI service")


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
