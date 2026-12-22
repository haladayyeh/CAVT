"""Agent tools = calls back into the .NET API's /internal endpoints.

Every call carries the user's JWT, so the API only ever returns what THIS user may see.
The AI service never reads the database directly while answering.
"""
import httpx

from . import config


class ApiTools:
    def __init__(self, user_jwt: str):
        self._client = httpx.AsyncClient(
            base_url=config.API_BASE_URL,
            headers={"Authorization": f"Bearer {user_jwt}", "X-Internal-Key": config.INTERNAL_KEY},
            timeout=30,
        )

    async def search(self, query: str, embedding: list[float] | None = None, top_k: int = 8,
                     source: str | None = None, status: str | None = None) -> list[dict]:
        r = await self._client.post("/internal/search", json={
            "query": query, "embedding": embedding, "topK": top_k, "source": source, "status": status})
        r.raise_for_status()
        return r.json()

    async def find_titles(self, term: str, page_size: int = 10) -> dict:
        """Document Explorer search (title, reference number, correspondent), same access policy in SQL.
        Returns {"total": n, "rows": [...]}; newest first."""
        r = await self._client.get("/api/documents", params={"q": term, "pageSize": page_size})
        r.raise_for_status()
        return r.json()

    async def get_document(self, doc_id: str) -> dict | None:
        r = await self._client.get(f"/internal/documents/{doc_id}")
        return None if r.status_code == 404 else r.raise_for_status().json()

    async def versions(self, doc_id: str) -> list[dict]:
        r = await self._client.get(f"/internal/documents/{doc_id}/versions")
        return [] if r.status_code == 404 else r.raise_for_status().json()

    async def followups(self, correspondent: str | None = None) -> list[dict]:
        r = await self._client.get("/internal/followups", params={"correspondent": correspondent} if correspondent else None)
        r.raise_for_status()
        return r.json()

    async def propose_action(self, type_: str, payload: dict, document_id: str | None = None) -> int:
        r = await self._client.post("/internal/actions", json={"type": type_, "documentId": document_id, "payload": payload})
        r.raise_for_status()
        return r.json()["id"]

    async def aclose(self):
        await self._client.aclose()
