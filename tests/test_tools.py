import unittest

from app.tools.tool_data import analyze, calculate, read_sheet

csv = "x,y\n1,20\n2,33\n4,50\n8,67\n16,80"


class TestTools(unittest.TestCase):
    def test_formula(self):
        self.assertAlmostEqual(
            calculate("michaelis_menten", dict(km=2, vmax=100, substrate=5))["v"], 500 / 7
        )
        with self.assertRaises(ValueError):
            calculate("hardy_weinberg", dict(p=1.5))

    def test_fit(self):
        out = analyze(read_sheet(csv.encode(), False), True)
        self.assertAlmostEqual(out["km"], 4, delta=0.1)

    def test_reject(self):
        with self.assertRaises(ValueError):
            read_sheet(b"X,Y\n1,2\n3,nan", False)
