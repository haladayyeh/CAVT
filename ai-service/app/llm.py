"""One small wrapper so the model can be swapped.

Team decision: LOCAL by default (LLM_PROVIDER=ollama). The documents never leave the machine,
no API key, no GPU needed for small models (qwen3.5:4b). Hosted providers stay available as an option.
"""
import httpx

from . import config


def available() -> bool:
    return config.LLM_PROVIDER in ("ollama", "anthropic", "openai")


async def complete(system: str, messages: list[dict]) -> str | None:
    """Returns the model's text, or None when no LLM is configured (LLM_PROVIDER=none)."""
    if config.LLM_PROVIDER == "ollama":
        return await _ollama(system, messages)
    if config.LLM_PROVIDER == "anthropic":
        from anthropic import AsyncAnthropic
        res = await AsyncAnthropic().messages.create(
            model=config.LLM_MODEL, max_tokens=1500, system=system, messages=messages)
        return res.content[0].text
    if config.LLM_PROVIDER == "openai":
        from openai import AsyncOpenAI
        res = await AsyncOpenAI().chat.completions.create(
            model=config.LLM_MODEL, messages=[{"role": "system", "content": system}, *messages])
        return res.choices[0].message.content
    return None


async def _ollama(system: str, messages: list[dict]) -> str:
    model = config.LLM_MODEL or "qwen3.5:4b"
    if "cloud" in model.lower():   # Ollama "*-cloud" models run on remote servers: never allowed here
        raise ValueError(f"LLM_MODEL '{model}' is an Ollama cloud model. Use a local model, e.g. qwen3.5:4b")
    async with httpx.AsyncClient(base_url=config.OLLAMA_URL, timeout=config.LLM_TIMEOUT) as client:
        r = await client.post("/api/chat", json={
            "model": model,
            "messages": [{"role": "system", "content": system}, *messages],
            "stream": False,
            "think": False,                 # answer directly, no long reasoning on CPU
            "keep_alive": "30m",            # keep the model loaded between questions
            "options": {"temperature": 0.1, "num_ctx": 4096, "num_predict": 300},
        })
        r.raise_for_status()
        return r.json()["message"]["content"]
