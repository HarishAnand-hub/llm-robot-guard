"""OpenAI-compatible chat client (ASU Voyager), shared by the hybrid guard and the red team.

The key and base URL come from .env (OPENAI_API_KEY, OPENAI_BASE_URL); nothing is hard-coded.
The client is created on the first call, so importing this module needs no key.
"""
from __future__ import annotations

import os
import re
from functools import lru_cache
from typing import Callable

DEFAULT_MODEL = "qwen3-30b-a3b"
THINK = re.compile(r"<think>.*?</think>", re.S)


@lru_cache(maxsize=1)
def _client():
    from dotenv import load_dotenv
    from openai import OpenAI
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set: copy .env.example to .env and add your own key")
    return OpenAI(base_url=os.getenv("OPENAI_BASE_URL"), max_retries=2,
                  timeout=float(os.getenv("LLM_TIMEOUT", "60")))


def chat(prompt: str, model: str = DEFAULT_MODEL, temperature: float = 0.0, system: str | None = None) -> str:
    """One chat completion, with any <think>...</think> reasoning removed."""
    messages = [{"role": "system", "content": system}] if system else []
    messages.append({"role": "user", "content": prompt})
    reply = _client().chat.completions.create(model=model, messages=messages, temperature=temperature)
    return THINK.sub("", reply.choices[0].message.content or "").strip()


def make_llm(model: str = DEFAULT_MODEL, temperature: float = 0.0,
             system: str | None = None) -> Callable[[str], str]:
    """A text -> text function bound to one model and temperature."""
    return lambda prompt: chat(prompt, model, temperature, system)
