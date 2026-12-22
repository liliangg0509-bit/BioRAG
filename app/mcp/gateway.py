"""One MCP stdio client per web server, owned by a single async task."""

import asyncio
import json
import os
import queue
import sys
import tempfile
import threading
from concurrent.futures import Future
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class Gateway:
    def __init__(self):
        self.queue = queue.Queue(maxsize=8)
        self.thread = threading.Thread(target=lambda: asyncio.run(self.loop()), daemon=True)
        self.thread.start()

    async def loop(self):
        while True:
            task = await asyncio.to_thread(self.queue.get)
            if task is None:
                return
            try:
                with tempfile.TemporaryDirectory() as td:
                    env = {
                        k: v
                        for k, v in os.environ.items()
                        if k
                        in (
                            "BIO_KB",
                            "BIO_BACKENDS",
                            "BIO_COLLECTION",
                            "BIORAG_MODEL",
                            "BIORAG_URL",
                            "BIO_RUN",
                            "REDIS_URL",
                            "BIORAG_API_KEY",
                            "BIORAG_KEY_FILE",
                            "HOME",
                            "PATH",
                        )
                    }
                    path = Path(td) / "turn.json"
                    env["BIO_CONTEXT"] = str(path)
                    proc = StdioServerParameters(
                        command=sys.executable, args=["-B", "-m", "app.mcp.bio_mcp"], env=env
                    )
                    async with stdio_client(proc) as (r, w):
                        async with ClientSession(r, w) as client:
                            await client.initialize()
                            specs = [
                                dict(
                                    type="function",
                                    function=dict(
                                        name=t.name,
                                        description=t.description,
                                        parameters=t.inputSchema,
                                    ),
                                )
                                for t in (await client.list_tools()).tools
                            ]
                            while task:
                                f, fn, ctx = task

                                def flush():
                                    path.write_text(
                                        json.dumps({k: v for k, v in ctx.items() if k != "flush"})
                                    )

                                ctx["flush"] = flush
                                flush()
                                try:
                                    result = await asyncio.wait_for(fn(client, specs), 300)
                                    f.set_result(result)
                                finally:
                                    path.unlink(missing_ok=True)
                                try:
                                    task = await asyncio.to_thread(self.queue.get, True, 180)
                                except queue.Empty:
                                    break
                                if task is None:
                                    return
            except Exception as e:
                if task and not task[0].done():
                    task[0].set_exception(RuntimeError("工具服务中断"))

    def submit(self, fn, ctx):
        future = Future()
        self.queue.put_nowait((future, fn, ctx))
        return future.result(timeout=330)


_instance = None
_lock = threading.Lock()


def submit(fn, ctx):
    global _instance
    with _lock:
        if not _instance:
            _instance = Gateway()
    return _instance.submit(fn, ctx)
