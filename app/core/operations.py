import hashlib
import json
import os
from functools import wraps

import redis
from langgraph.graph import END, START, StateGraph
from prometheus_client import Counter, Histogram

cache = redis.Redis.from_url(
    os.getenv("REDIS_URL", "redis://127.0.0.1:16379/0"),
    socket_connect_timeout=0.3,
    socket_timeout=0.5,
)
CACHE = Counter("biorag_cache", "Retrieval cache events", ["status"])
STAGE = Histogram("biorag_stage_seconds", "Node duration", ["node"])
REQUESTS = Counter("biorag_requests", "Request outcome", ["outcome"])


def cached(fn):
    @wraps(fn)
    def lookup(q, revs):
        key = "bio:dense:v1:" + hashlib.sha256(json.dumps([q, revs]).encode()).hexdigest()
        try:
            raw = cache.get(key)
            if raw:
                data = json.loads(raw)
                if (
                    isinstance(data, list)
                    and len(data) == len(q)
                    and all(
                        isinstance(row, list) and all(isinstance(k, str) for k in row)
                        for row in data
                    )
                ):
                    CACHE.labels("hit").inc()
                    return data
        except (redis.RedisError, ValueError):
            CACHE.labels("unavailable").inc()
        CACHE.labels("miss").inc()
        data = fn(q, revs)
        try:
            cache.setex(key, 1800, json.dumps(data))
        except redis.RedisError:
            CACHE.labels("write_error").inc()
        return data

    return lookup


def workflow(retrieve, grade, generate, verify):
    graph = StateGraph(dict)
    for f in (retrieve, grade, generate, verify):

        def node(state, fn=f):
            with STAGE.labels(fn.__name__).time():
                state["nodes"].append(fn.__name__)
                return fn(state)

        graph.add_node(f.__name__, node)
    graph.add_edge(START, "retrieve")
    graph.add_conditional_edges(
        "retrieve", lambda s: "generate" if s.get("stop") else "grade", ["generate", "grade"]
    )
    graph.add_conditional_edges(
        "grade", lambda s: "generate" if s.get("stop") else "retrieve", ["generate", "retrieve"]
    )
    graph.add_conditional_edges(
        "generate", lambda s: "verify" if s["result"].get("generated") else END, ["verify", END]
    )
    graph.add_edge("verify", END)
    return graph.compile()
