import unittest
from unittest.mock import patch

from app.core import operations as ops


class TestGraph(unittest.TestCase):
    def test_retry(self):
        def retrieve(s):
            return s

        def grade(s):
            return dict(s, stop=s["nodes"].count("grade") == 2)

        def generate(s):
            return dict(s, result={"generated": True})

        def verify(s):
            return s

        out = ops.workflow(retrieve, grade, generate, verify).invoke({"nodes": []})
        self.assertEqual(out["nodes"], ["retrieve", "grade"] * 2 + ["generate", "verify"])

    def test_redis_down(self):
        @ops.cached
        def lookup(q, revs):
            return [["chunk"]]

        with (
            patch.object(ops.cache, "get", side_effect=ops.redis.ConnectionError()),
            patch.object(ops.cache, "setex", side_effect=ops.redis.ConnectionError()),
        ):
            self.assertEqual(lookup(["q"], ["v1"]), [["chunk"]])

    def test_cache(self):
        @ops.cached
        def lookup(q, revs):
            raise AssertionError()

        with patch.object(ops.cache, "get", return_value=b'[["chunk"]]'):
            self.assertEqual(lookup(["q"], ["v1"]), [["chunk"]])
