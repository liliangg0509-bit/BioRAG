import unittest
from unittest.mock import patch

from app.api import server
from app.core.demo import respond, samples
from app.mcp.bio_mcp import scientific_calculator


class Offline(unittest.TestCase):
    @patch.dict(server.docs, samples(), clear=True)
    @patch.object(server, "DEMO", True)
    def test_retrieval(self):
        state = {"turns": [{"q": "什么是竞争性抑制？"}], "sheet": None}
        out = respond("它对 Km 有何影响？", state, lambda *_: None)
        self.assertIn("Vmax", out["extract"][0])
        self.assertEqual(out["evidence"][0]["chunk_id"], "demo-1")

    def test_calculator(self):
        out = scientific_calculator("michaelis_menten", {"km": 2, "vmax": 100, "substrate": 5})
        self.assertAlmostEqual(out["v"], 500 / 7)
