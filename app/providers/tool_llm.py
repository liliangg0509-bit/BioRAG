from app.core import config

"""Yali chat and SSE transport. Never replay partial responses."""
import json
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import certifi

from app.providers.yali import MODEL, URL


def chat(messages, tools=None, emit=None):
    key = config.api_key()
    payload = dict(
        model=MODEL,
        messages=messages,
        thinking={"type": "disabled"},
        temperature=0,
        max_tokens=2200,
        stream=bool(emit),
    )
    if tools:
        payload.update(tools=tools, tool_choice="auto")
    req = Request(
        URL,
        json.dumps(payload).encode(),
        {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    for attempt in range(2):
        try:
            resp = urlopen(
                req, timeout=75, context=ssl.create_default_context(cafile=certifi.where())
            )
            break
        except (HTTPError, URLError, TimeoutError) as e:
            if attempt or getattr(e, "code", 503) not in (429, 500, 502, 503, 504):
                raise
            time.sleep(1)
    with resp:
        if not emit:
            return json.load(resp)["choices"][0]["message"]
        text = ""
        calls = {}
        finished = False
        for raw in resp:
            if not raw.startswith(b"data:"):
                continue
            part = raw[5:].strip()
            if part == b"[DONE]":
                break
            for choice in json.loads(part).get("choices", []):
                delta = choice.get("delta", {})
                token = delta.get("content")
                if token:
                    text += token
                    emit("token", token)
                for c in delta.get("tool_calls", []):
                    target = calls.setdefault(
                        c["index"],
                        dict(id="", type="function", function=dict(name="", arguments="")),
                    )
                    if c.get("id"):
                        target["id"] = c["id"]
                    for k in ("name", "arguments"):
                        target["function"][k] += c.get("function", {}).get(k) or ""
                if choice.get("finish_reason") in ("stop", "tool_calls"):
                    finished = True
        if not finished:
            raise RuntimeError("incomplete response")
        return dict(role="assistant", content=text, tool_calls=list(calls.values()))
