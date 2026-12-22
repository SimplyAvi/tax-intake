"""The one outbound connection the app makes: to the model server on this computer."""
from __future__ import annotations

import base64
import json
import urllib.request

from .config import check_loopback_url


class ModelError(Exception):
    pass


def chat(host: str, model: str, schema: dict, prompt: str, images: list[bytes], timeout: int = 1800) -> dict:
    """Ask the model for one JSON answer shaped by schema. Thinking is off: the default qwen3-vl tag thinks and never answers."""
    check_loopback_url(host)
    body = {"model": model, "stream": False, "think": False, "format": schema, "keep_alive": "60m",
            "options": {"temperature": 0, "seed": 0, "num_ctx": 12288 if len(images) > 1 else 8192, "num_predict": 6000},
            "messages": [{"role": "user", "content": prompt, "images": [base64.b64encode(i).decode() for i in images]}]}
    req = urllib.request.Request(f"{host}/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
        return json.loads(data["message"]["content"])
    except (OSError, KeyError, ValueError) as e:
        raise ModelError(f"the model did not answer ({type(e).__name__}): is Ollama running with {model}?") from None


def alive(host: str) -> bool:
    try:
        check_loopback_url(host)
        with urllib.request.urlopen(f"{host}/api/tags", timeout=3):
            return True
    except Exception:
        return False
