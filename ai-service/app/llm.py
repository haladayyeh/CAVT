"""One small wrapper so the model can be swapped (API now, local model in the roadmap)."""
from . import config


async def complete(system: str, messages: list[dict]) -> str | None:
    """Returns the model's text, or None when no LLM is configured (LLM_PROVIDER=none)."""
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
