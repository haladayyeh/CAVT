"""One small wrapper so the model can be swapped.

Team decision: LOCAL by default (LLM_PROVIDER=ollama). The documents never leave the machine,
no API key, no GPU needed for small models (qwen3.5:4b). Hosted providers stay available as an option.
"""
import logging
import time

import httpx

from . import config

log = logging.getLogger("uvicorn.error")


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


async def warm_up() -> None:
    """Ask Ollama to load the model and keep it (no prompt, no answer). Never fails the service."""
    if config.LLM_PROVIDER != "ollama":
        return
    try:
        async with httpx.AsyncClient(base_url=config.OLLAMA_URL, timeout=120) as client:
            await client.post("/api/generate", json={"model": config.LLM_MODEL or "qwen3.5:4b", "keep_alive": "30m",
                                                          "options": config.llm_gpu_options()})
        log.info("llm warm: model loaded")
    except Exception as error:      # Ollama not up yet: the first question will load it
        log.warning("llm warm-up skipped: %s", error)


async def _ollama(system: str, messages: list[dict]) -> str:
    model = config.LLM_MODEL or "qwen3.5:4b"
    if "cloud" in model.lower():   # Ollama "*-cloud" models run on remote servers: never allowed here
        raise ValueError(f"LLM_MODEL '{model}' is an Ollama cloud model. Use a local model, e.g. qwen3.5:4b")
    started = time.perf_counter()
    async with httpx.AsyncClient(base_url=config.OLLAMA_URL, timeout=config.LLM_TIMEOUT) as client:
        r = await client.post("/api/chat", json={
            "model": model,
            "messages": [{"role": "system", "content": system}, *messages],
            "stream": False,
            "think": False,                 # answer directly, no long reasoning on CPU
            "keep_alive": "30m",            # keep the model loaded between questions
            # temperature 0 + a fixed seed: the same question on the same sources gets the same answer, so a change
            # in the eval comes from a change in the code, not from chance
            "options": {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 250,
                        **config.llm_gpu_options()},
        })
        r.raise_for_status()
        data = r.json()
        # where the seconds go on CPU: reading the prompt vs writing the answer (for tuning, no content logged)
        log.info("llm %.1fs: prompt %s tok in %.1fs, answer %s tok in %.1fs, load %.1fs",
                 time.perf_counter() - started, data.get("prompt_eval_count"),
                 (data.get("prompt_eval_duration") or 0) / 1e9, data.get("eval_count"),
                 (data.get("eval_duration") or 0) / 1e9, (data.get("load_duration") or 0) / 1e9)
        return data["message"]["content"]
