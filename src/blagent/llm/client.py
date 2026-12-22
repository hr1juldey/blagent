"""The one model client: Anthropic-protocol messages, images as JPEG bytes.
The key is a field(repr=False): it is sent, never shown. asdict() carries no key."""
from __future__ import annotations

import base64
import dataclasses
import json
import os
import pathlib
import urllib.request

DEFAULT_CONFIG = pathlib.Path.home() / ".config" / "blagent" / "opus.json"


@dataclasses.dataclass(frozen=True)
class LlmConfig:
    endpoint: str
    model: str
    key: str = dataclasses.field(repr=False)
    max_tokens: int = 4096

    def asdict(self) -> dict:
        d = dataclasses.asdict(self)
        d.pop("key", None)
        return d


def load_config(path: str | os.PathLike | None = None) -> LlmConfig:
    p = pathlib.Path(path or os.environ.get("BLAGENT_LLM_CONFIG") or DEFAULT_CONFIG)
    text = p.read_text()
    d = json.loads("\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#")))
    env = d.get("env", d)
    key = env.get("ANTHROPIC_AUTH_TOKEN") or env.get("ANTHROPIC_API_KEY") or env.get("key", "")
    return LlmConfig(endpoint=env.get("ANTHROPIC_BASE_URL", env.get("endpoint", "")),
                    model=env.get("ANTHROPIC_MODEL", env.get("model", "")),
                    key=key, max_tokens=int(env.get("max_tokens", 4096)))


def chat(messages: list[dict], images: list[bytes] | None = None,
         cfg: LlmConfig | None = None, max_tokens: int | None = None) -> str:
    cfg = cfg or load_config()
    msgs = [dict(m) for m in messages]
    if images:
        last = dict(msgs[-1])
        content = last.get("content", "")
        blocks = ([{"type": "text", "text": content}] if isinstance(content, str) else list(content))
        for b in images:
            blocks.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                        "data": base64.b64encode(b).decode()}})
        last["content"] = blocks
        msgs[-1] = last
    body = {"model": cfg.model, "max_tokens": max_tokens or cfg.max_tokens, "messages": msgs}
    req = urllib.request.Request(
        cfg.endpoint.rstrip("/") + "/v1/messages",
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "anthropic-version": "2023-06-01",
                 "x-api-key": cfg.key, "Authorization": "Bearer " + cfg.key})
    with urllib.request.urlopen(req, timeout=600) as r:
        return "".join(blk.get("text", "") for blk in json.load(r)["content"])
