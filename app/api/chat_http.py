import json
import logging

from app.core.operations import REQUESTS
from app.memory.dialogue import process


def stream(handler, req):
    handler.send_response(200)
    handler.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Connection", "close")
    handler.end_headers()
    handler.close_connection = True

    def emit(event, data):
        try:
            handler.wfile.write((json.dumps([event, data], ensure_ascii=False) + "\n").encode())
            handler.wfile.flush()
        except OSError:
            pass

    try:
        item = process(req, emit)
        if item.get("strategy"):
            REQUESTS.labels(item["strategy"]).inc()
        emit("done", item)
    except Exception as exc:
        logging.warning("dialogue failed: %s", type(exc).__name__)
        REQUESTS.labels("error").inc()
        emit(
            "error",
            "请检查图片、表格数据或问题长度。"
            if isinstance(exc, ValueError)
            else "本轮未完成，请检查服务连接后重试。此前对话已保留。",
        )
