from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.core import operations as ops

"""BioRAG local workbench. Only uses the local textbook corpus."""
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from app.core.config import DEMO, FRONTEND, OFFLINE, ROOT, RUN
from app.providers import yali
from app.retrieval import adaptive
from app.retrieval import multimodal as mm
from upstream.fusion import RetrievedChunk, reciprocal_rank_fusion

HERE = Path(__file__).resolve().parent
PORT = int(os.getenv("BIO_PORT", "18741"))
docs = {}


def local(q, limit=24):
    if DEMO or not (ROOT / "关键词/textbooks.sqlite").exists():
        return [
            key
            for score, key in sorted(
                ((len(terms(q) & terms(d["text"])), k) for k, d in docs.items()), reverse=True
            )
            if score
        ][:limit]
    from app.retrieval.portable import keywords

    return keywords(ROOT, q, limit)


def plan(q):
    options = re.split(r"(?:^|\s)[A-H][.．、：:)]", q)
    if len(options) > 2:
        return "逐项检索", [s.strip() for s in options[1:] if s.strip()]
    parts = [p.strip() for p in re.split(r"[；;\n]+", q) if p.strip()]
    if len(parts) > 1:
        return "分题检索", parts
    return "单次检索", []


def terms(q):
    q = re.sub(r"[{} _\\]", "", q)
    return set(re.findall(r"(?=([\u4e00-\u9fff]{2}|[a-zA-Z]{2,}))", q.lower()))


def query(q):
    route, parts = plan(q)
    queries = list(dict.fromkeys([q, *parts]))
    lists = [local(s) for s in queries]
    fused = reciprocal_rank_fusion([[RetrievedChunk(k) for k in ids] for ids in lists])
    order = [x.chunk_id for x in fused if x.chunk_id in docs]
    picks = []
    # Reserve a slot per subquestion when available, then fill by fused rank.
    for ids in lists[1:]:
        k = next((k for k in order if k in ids[:4] and k not in picks), None)
        if k:
            picks.append(k)
    picks = list(dict.fromkeys(picks + order))[: max(6, len(parts))]
    chosen = []
    for part, hits in zip(parts or [q], lists[1:] or lists):
        words = terms(part)
        candidates = []
        for k in hits:
            if k not in docs:
                continue
            for sentence in re.split(r"(?<=[。！？；])", docs[k]["text"]):
                s = sentence.strip()
                if len(s) < 15:
                    continue
                if "竞争性抑制" in part:
                    concept = re.search(r"[非反]?竞争性抑制", part).group()
                    if concept not in re.findall(r"[非反]?竞争性抑制", s):
                        continue
                    if concept == "竞争性抑制" and re.search("[非反]竞争性抑制", s):
                        continue
                overlap = words & terms(s)
                if len(overlap) < min(2, len(words)) or not overlap:
                    continue
                score = len(overlap) + 3 * len({"km", "vmax"} & overlap) - min(len(s), 500) / 500
                candidates.append((score, k, s))
        chosen.append(max(candidates, default=(0, None, "")))
    picks = list(dict.fromkeys([k for _, k, _ in chosen if k] + picks))[: max(6, len(parts))]
    evidence = [docs[k] for k in picks]
    lines = [
        f"[{picks.index(k) + 1}] {s}" if k else "未找到可摘录的匹配句。" for _, k, s in chosen
    ]
    return dict(route=route, queries=queries, count=len(order), evidence=evidence, extract=lines)


class Handler(BaseHTTPRequestHandler):
    def send(self, b, typ="application/json", code=200):
        self.send_response(code)
        self.send_header("Content-Type", typ + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/":
            self.send((FRONTEND / "index.html").read_bytes(), "text/html")
        elif self.path == "/classic":
            self.send((FRONTEND / "classic.html").read_bytes(), "text/html")
        elif self.path.startswith("/fig/") and self.path[5:] in mm.files:
            path = mm.FIG / self.path[5:]
            if path.is_file():
                self.send(path.read_bytes(), "image/jpeg")
            else:
                self.send_error(404)
        elif re.fullmatch(r"/reports/[0-9a-f]{32}\.(pdf|png)", self.path):
            path = RUN / self.path[1:]
            if not path.is_file():
                return self.send_error(404)
            raw = path.read_bytes()
            self.send_response(200)
            self.send_header(
                "Content-Type", "application/pdf" if path.suffix == ".pdf" else "image/png"
            )
            self.send_header("Cache-Control", "private, no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif self.path == "/metrics":
            self.send(generate_latest(), CONTENT_TYPE_LATEST.split(";")[0])
        elif self.path == "/health":
            self.send(json.dumps(dict(chunks=len(docs), offline=OFFLINE, demo=DEMO)).encode())
        else:
            self.send_error(404)

    def do_POST(self):
        if (
            self.path not in ("/query", "/chat")
            or self.headers.get("Content-Type") != "application/json"
            or self.headers.get("Host") != f"127.0.0.1:{PORT}"
        ):
            return self.send_error(403)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 11000000:
                raise ValueError()
            data = json.loads(self.rfile.read(n))
            if self.path == "/chat":
                from app.api.chat_http import stream

                return stream(self, data)
            q = data["question"].strip()
            parts = plan(q)[1]
            image = None
            if data.get("image"):
                if not (data.get("adaptive") or data.get("tools")):
                    raise ValueError()
                try:
                    image, reading = mm.read_question(data["image"])
                except Exception:
                    return self.send(
                        '{"error":"读图失败，请检查图片格式、尺寸或模型接口。"}'.encode(),
                        code=422,
                    )
                route, opts = plan(reading)
                if not parts and route == "逐项检索":
                    parts = opts[:8]
                q = (q or "请根据题图和教材解释相关问题") + "\n题图识别内容：" + reading
            if not 0 < len(q) <= 3000 or len(parts) > 8:
                raise ValueError()
            if data.get("tools") is True:
                import asyncio

                from app.agents import assistant_tools

                try:
                    result = asyncio.run(
                        asyncio.wait_for(assistant_tools.run(q, data.get("sheet")), timeout=300)
                    )
                except ValueError as err:
                    return self.send(
                        json.dumps({"error": "表格格式或数值错误，请检查前两列。"}).encode(),
                        code=400,
                    )
                except Exception as err:
                    print("MCP failure", type(err).__name__, flush=True)
                    return self.send(
                        '{"error":"工具问答中断，请检查模型接口和 MCP 服务。"}'.encode(), code=503
                    )
            elif data.get("adaptive") is True:
                try:
                    result = adaptive.run(q, parts, ROOT, docs, local, image)
                except Exception as exc:
                    result = query(" ".join(q.split()))
                    result["notice"] = (
                        "增强模式不可用，已退回本地检索（" + type(exc).__name__ + "）"
                    )
            else:
                result = query(q)
                if data.get("yali") is True or data.get("legacy") is True:
                    result = yali.answer(q, result)
            ops.REQUESTS.labels(
                "fallback"
                if result.get("notice")
                else "answer"
                if result.get("generated")
                else "local"
            ).inc()
            if image:
                result["reading"] = reading
            self.send(json.dumps(result, ensure_ascii=False).encode())
        except (ValueError, KeyError, AttributeError, TypeError):
            self.send('{"error":"请检查问题格式，最多 3000 字、8 个分项。"}'.encode(), code=400)
        except Exception:
            self.send('{"error":"检索服务不可用。请检查本机教材索引。"}'.encode(), code=503)


def load_docs():
    if DEMO:
        from app.core.demo import samples

        docs.update(samples())
        return
    for path in sorted((ROOT / "chunks").glob("b*.jsonl")):
        with path.open() as f:
            for line in f:
                d = json.loads(line)
                docs[d["chunk_id"]] = dict(
                    chunk_id=d["chunk_id"], title=d["title"], locator=d["locator"], text=d["text"]
                )
    if not docs:
        raise RuntimeError("未找到教材，请设置 BIO_KB")


def main():
    load_docs()
    print(len(docs), f"http://127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer((os.getenv("BIO_BIND", "127.0.0.1"), PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
