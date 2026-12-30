"""One sequential, non-streaming vision request per page."""

import base64
import json
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

DEFAULT_MODELS = ("glm-ocr:latest", "qwen3-vl:2b-instruct", "gemma3:4b")
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 768}
TRANSCRIBE = (
    "Transcribe every visible word, number and punctuation mark in reading order. "
    "Preserve spelling, case, symbols and line breaks. Read columns top to bottom, "
    "left to right. For tables, write one row per line with cells separated by spaces. "
    "Return only plain text. Do not add Markdown, commentary or corrections."
)


def prompt_for(model: str) -> str:
    if model.split(":")[0] == "glm-ocr":
        return "Text Recognition:"
    return TRANSCRIBE


class Ollama:
    def __init__(self, url: str, timeout: int, *, long_pages: bool = False):
        parts = urlsplit(url)
        if (
            parts.scheme not in {"http", "https"}
            or not parts.hostname
            or parts.query
            or parts.fragment
            or parts.username is not None
        ):
            raise ValueError(
                "Use an HTTP(S) base URL without credentials, query or fragment"
            )
        self.base = url.rstrip("/") + "/api/"
        self.timeout = timeout
        self.options = OPTIONS | (
            {"num_ctx": 6144, "num_predict": 1536} if long_pages else {}
        )

    def request(self, path: str, payload: dict | None = None) -> dict:
        data = json.dumps(payload).encode() if payload is not None else None
        req = Request(self.base + path, data, {"Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=self.timeout) as response:
                result = json.load(response)
        except HTTPError as error:
            detail = error.read(500).decode(errors="replace")
            raise ValueError(f"Ollama HTTP {error.code} {detail}") from error
        if not isinstance(result, dict) or "error" in result:
            raise ValueError(f"Invalid Ollama response {str(result)[:300]}")
        return result

    def inventory(self, names: list[str]) -> dict:
        tags = {item["name"]: item for item in self.request("tags")["models"]}
        models = {}
        for name in names:
            tag = name if ":" in name.rsplit("/", 1)[-1] else name + ":latest"
            if tag in models:
                raise ValueError(f"Duplicate model {tag}")
            if tag not in tags:
                raise ValueError(
                    f"Missing {tag}. Run 'ollama pull {tag}' on the server."
                )
            item = tags[tag]
            if (
                item.get("remote_model")
                or item.get("remote_host")
                or tag.endswith("-cloud")
            ):
                raise ValueError(f"Select local weights for {tag}")
            models[tag] = {
                "digest": item["digest"],
                "bytes": item["size"],
                "quantization": item["details"]["quantization_level"],
                "parameters": item["details"]["parameter_size"],
                "prompt": prompt_for(tag),
            }
        return models

    def transcribe(self, name: str, prompt: str, image: bytes) -> dict:
        message = {
            "role": "user",
            "content": prompt,
            "images": [base64.b64encode(image).decode("ascii")],
        }
        start = time.perf_counter()
        data = self.request(
            "chat",
            {
                "model": name,
                "messages": [message],
                "stream": False,
                "options": self.options,
            },
        )
        seconds = time.perf_counter() - start
        if data.get("done") is not True or not isinstance(
            data.get("message", {}).get("content"), str
        ):
            raise ValueError("Ollama returned an incomplete response")
        return {
            "text": data["message"]["content"],
            "seconds": round(seconds, 4),
            "reason": data.get("done_reason"),
            "load_ns": data.get("load_duration"),
            "prompt_tokens": data.get("prompt_eval_count"),
            "output_tokens": data.get("eval_count"),
        }
