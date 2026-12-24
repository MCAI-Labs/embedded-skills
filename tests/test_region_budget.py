"""Run only the explicitly selected budget example from an installed project."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BudgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        subprocess.run([sys.executable, "-B", str(ROOT / "tools/skills.py"), "install",
                        "common", "--project", str(cls.work), "--apply"],
                       cwd=cls.work, check=True, stdout=subprocess.PIPE, timeout=15)
        cls.skill = cls.work / ".agents/skills/embedded-verification"

    def run_example(self, spec=None, status=0):
        if spec is None:
            data = self.skill / "assets/examples/region-budget.json"
        else:
            data = self.work / "input.json"
            data.write_bytes(json.dumps(spec).encode())
        before = data.read_bytes()
        result = subprocess.run(
            [sys.executable, "-I", "-B", "scripts/region_budget.py", str(data)],
            cwd=self.skill, text=True, capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, status, result)
        self.assertEqual(data.read_bytes(), before)
        if status:
            self.assertEqual(result.stdout, "")
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        return json.loads(result.stdout)

    def test_sample_fragmentation(self):
        self.assertEqual(self.run_example(), {
            "region": "example-sram", "capacity": 8192,
            "used": 5120, "free": 3072, "largest_gap": 2048,
        })

    def test_unsorted_adjacent_and_full(self):
        result = self.run_example({"region": "fixture", "capacity": 10, "segments": [
            {"name": "high", "offset": 4, "size": 6},
            {"name": "low", "offset": 0, "size": 4},
        ]})
        self.assertEqual((result["used"], result["free"], result["largest_gap"]), (10, 0, 0))

    def test_bad_ranges_are_not_reported_as_free(self):
        for offset, size, error in ((4, 2, "overlaps"), (6, 5, "exceeds"),
                                    (-1, 1, "offset"), (6, 0, "size"), (6, True, "size")):
            with self.subTest(offset=offset, size=size):
                message = self.run_example({"region": "fixture", "capacity": 10, "segments": [
                    {"name": "A", "offset": 0, "size": 5},
                    {"name": "B", "offset": offset, "size": size},
                ]}, status=2)
                self.assertIn(error, message)
