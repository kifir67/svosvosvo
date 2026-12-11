"""Одна фиксированная модель в локальной Ollama."""

import asyncio


MODEL = "qwen2.5:1.5b"
ENDPOINT = "http://127.0.0.1:11434/api/generate"


class ModelUnavailable(RuntimeError):
    """Модель отсутствует, недоступна или не ответила за отведённое время."""


async def generate(question: str, timeout: float) -> str:
    try:
        import httpx
    except ImportError as error:
        raise ModelUnavailable("Для проверки через Ollama установите httpx.") from error
    payload = {
        "model": MODEL,
        "prompt": question,
        "stream": False,
        "keep_alive": "10m",
        "options": {"temperature": 0, "seed": 42, "num_ctx": 2048, "num_predict": 128},
    }
    async with httpx.AsyncClient(trust_env=False, follow_redirects=False) as client:
        request = client.post(ENDPOINT, json=payload)
        try:
            response = await asyncio.wait_for(request, timeout=timeout)
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise ModelUnavailable(f"Нет ответа от локальной {MODEL}.") from error
    data = response.json()
    if not isinstance(data, dict) or not isinstance(data.get("response"), str):
        raise ModelUnavailable("Ollama вернула неожиданный ответ.")
    text = data["response"].strip()
    return text


def ask(question: str, *, timeout: float = 19) -> str:
    try:
        return asyncio.run(generate(question, timeout))
    except (TimeoutError, ValueError) as error:
        raise ModelUnavailable(f"Нет ответа от локальной {MODEL}.") from error
