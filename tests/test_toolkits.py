"""Run reviewed examples from installed profiles with synthetic input only."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from tools.skills import catalog

ROOT = Path(__file__).resolve().parents[1]
# Isolated mode ignores PYTHONUTF8. The installer writes Chinese to a pipe on Windows.
PYTHON = [sys.executable, "-I", "-X", "utf8", "-B"]
# Never derive executable commands from manifests, Markdown, examples or directory listings.
EXAMPLES = {
    "embedded-schematic-reader": (
        "scripts/net_path.py", "assets/examples/net-path.json",
    ),
    "embedded-spec-reader": (
        "scripts/traceability.py", "assets/examples/traceability.json",
    ),
    "embedded-datasheet-extractor": (
        "scripts/pin_mux.py", "assets/examples/pin-mux.json",
    ),
    "embedded-circuit-check": (
        "scripts/net_owners.py", "assets/examples/net-owners.json",
    ),
    "embedded-architecture": (
        "scripts/layer_path.py", "assets/examples/layer-path.json",
    ),
    "embedded-module-manager": (
        "scripts/module_closure.py", "assets/examples/module-closure.json",
    ),
    "embedded-port-contract": (
        "scripts/buffer_events.py", "assets/examples/buffer-events.json",
    ),
    "embedded-sdk-adapter": (
        "scripts/contract_diff.py", "assets/examples/contract-diff.json",
    ),
    "embedded-peripheral-drivers": (
        "scripts/fifo_window.py", "assets/examples/fifo-window.json",
    ),
    "embedded-c-runtime": (
        "scripts/buffer_bounds.py", "assets/examples/buffer-bounds.json",
    ),
    "embedded-c-build": (
        "scripts/symbol_diff.py", "assets/examples/symbol-diff.txt",
        "--before", "assets/examples/before.txt",
    ),
    "embedded-rust-runtime": (
        "scripts/feature_paths.py", "assets/examples/feature-paths.json",
    ),
    "jieli-sdk-analysis": (
        "scripts/watch_macros.py", "assets/examples/watch-macros.txt",
    ),
    "jieli-build": (
        "scripts/app_layout.py", "assets/examples/app-layout.json",
        "--app", "assets/examples/mock-app.bin",
    ),
}


class InstalledExampleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = TemporaryDirectory(prefix="skill-examples-")
        cls.addClassCleanup(temporary.cleanup)
        cls.work = Path(temporary.name)
        for profile in ("jieli-br33", "rust"):
            project = cls.work / profile
            project.mkdir()
            cli = [*PYTHON, str(ROOT / "tools/skills.py")]
            options = [profile, "--project", str(project)]
            subprocess.run(cli + ["install", *options, "--apply"], cwd=cls.work,
                           check=True, timeout=20, stdout=subprocess.PIPE)
            # Check the entire installed tree again after all examples have run.
            cls.addClassCleanup(subprocess.run, cli + ["verify", *options], cwd=cls.work,
                                check=True, timeout=20, stdout=subprocess.PIPE)

    def folder(self, skill):
        profile = "rust" if skill == "embedded-rust-runtime" else "jieli-br33"
        return self.work / profile / ".agents/skills" / skill

    def sample(self, skill):
        return json.loads((self.folder(skill) / EXAMPLES[skill][1]).read_bytes())

    def run_case(self, skill, data=None, *, error=False, options=None):
        script, asset, *extra = EXAMPLES[skill]
        folder = self.folder(skill)
        if data is not None:
            path = self.work / "case.txt"
            path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
            asset = str(path)
        path = folder / asset
        before = path.read_bytes()
        command = [*PYTHON, script, asset]
        result = subprocess.run(command + (extra if options is None else options),
                                cwd=folder, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2 if error else 0, result)
        self.assertEqual(path.read_bytes(), before)
        if error:
            self.assertEqual(result.stdout, b"")
            self.assertIn(b"error:", result.stderr)
            self.assertNotIn(b"Traceback", result.stderr)
            return
        return json.loads(result.stdout)

    def test_script_coverage_and_documented_invocations(self):
        reviewed = {key: args[0] for key, args in EXAMPLES.items()}
        reviewed["embedded-verification"] = "scripts/region_budget.py"  # test_region_budget
        shipped = {(name, path) for group in catalog(ROOT).values()
                   for name, files in group.items() for path in files
                   if path.startswith("scripts/") and path.endswith(".py")}
        self.assertEqual(shipped, set(reviewed.items()))
        for name, args in EXAMPLES.items():
            with self.subTest(skill=name):
                folder = self.folder(name)
                reference = Path(args[1]).stem + ".md"
                guide = (folder / "references" / reference).read_text(encoding="utf-8")
                self.assertIn("python3 -B " + " ".join(args), guide)
                for arg in args:
                    if arg.startswith(("assets/", "scripts/")):
                        self.assertIn(f"(../{arg})", guide)
                self.assertIn(f"(references/{reference})",
                              (folder / "SKILL.md").read_text(encoding="utf-8"))

    def test_bad_input_is_not_a_clean_report(self):
        for name, args in EXAMPLES.items():
            with self.subTest(skill=name):
                self.run_case(name, b"{}", error=True)
                if args[1].endswith(".json"):
                    self.run_case(name, b'{"a": 1, "a": 2}', error=True)
                self.run_case(name, b"\xff\xfe", error=True)

    def test_populated_path_wins_over_unknown_shortcut(self):
        skill = "embedded-schematic-reader"
        result = self.run_case(skill)
        self.assertEqual(result["TP1"]["path"], ["PA2", "R1", "TX", "R2", "TP1"])
        self.assertEqual(result["TP2"]["unknown"], ["SJ2"])
        self.assertEqual(result["J3"]["state"], "unreached")
        data = self.sample(skill)
        data["bridges"][2]["state"] = "fitted"
        self.assertEqual(self.run_case(skill, data)["TP1"]["path"], ["PA2", "SJ1", "TP1"])
        data["bridges"][0]["b"] = "missing"
        self.run_case(skill, data, error=True)

    def test_old_evidence_and_current_failures(self):
        skill = "embedded-spec-reader"
        result = self.run_case(skill)
        self.assertEqual(result["stale"], ["T1"])
        self.assertEqual(result["orphan"], ["T3"])
        self.assertEqual(result["coverage"], {"wake": "uncovered", "sleep": "pending"})
        data = self.sample(skill)
        first = data["cases"][0]
        first["revision"] = "2"
        self.assertEqual(self.run_case(skill, data)["coverage"]["wake"], "pass")
        data["cases"].append(dict(first, id="T4", result="fail"))
        self.assertEqual(self.run_case(skill, data)["coverage"]["wake"], "fail")
        del first["evidence"]
        self.run_case(skill, data, error=True)

    def test_exact_package_and_conflicting_citations(self):
        skill = "embedded-datasheet-extractor"
        result = self.run_case(skill)
        self.assertEqual([result[k]["state"] for k in ("PA1", "PA2", "PA3")],
                         ["excluded", "conditional", "unknown"])
        data = self.sample(skill)
        data["records"][1]["package"] = "Q32"
        result = self.run_case(skill, data)
        self.assertEqual(result["PA1"]["state"], "conflict")
        self.assertEqual(len(result["PA1"]["evidence"]), 2)
        del data["records"][2]["condition"]
        self.run_case(skill, data, error=True)

    def test_simultaneous_drive_and_uncertain_rails(self):
        skill = "embedded-circuit-check"
        active, transition, off = self.run_case(skill)
        self.assertFalse(active["issues"])
        self.assertEqual(transition["issues"], ["possible_contention"])
        self.assertEqual(off["issues"], ["unknown_driver", "unknown_voltage"])
        data = self.sample(skill)
        data["snapshots"][0].update(high_mv=3300, pull="absent")
        self.assertEqual(self.run_case(skill, data)[0]["issues"], ["pull_absent", "above_limit"])
        data["snapshots"][0]["high_mv"] = False
        self.run_case(skill, data, error=True)

    def test_layer_cycle_and_indirect_violation(self):
        skill = "embedded-architecture"
        result = self.run_case(skill)
        self.assertEqual(result["direct"], [["screen", "lcd"]])
        self.assertEqual(result["forbidden_paths"], [["watch", "screen", "lcd"]])
        self.assertEqual(result["cycles"]["screen"], ["screen", "lcd", "screen"])
        data = self.sample(skill)
        data["edges"].pop(1)
        self.assertEqual(self.run_case(skill, data), {"cycles": {}, "direct": [], "forbidden_paths": []})
        data["edges"].append(["watch", "typo"])
        self.run_case(skill, data, error=True)

    def test_feature_pruning_disabled_chain_and_provider_ambiguity(self):
        skill = "embedded-module-manager"
        result = self.run_case(skill)
        self.assertEqual(result["init_order"], ["bus", "optical", "spo2"])
        self.assertEqual(result["paths"]["bus"], ["spo2", "optical", "bus"])
        self.assertNotIn("heart", result["paths"])
        data = self.sample(skill)
        data["disabled"].append("bus")
        data["roots"].append("other")
        result = self.run_case(skill, data)
        self.assertIsNone(result["init_order"])
        self.assertIn({"disabled_path": ["spo2", "optical", "bus"]}, result["issues"])
        self.assertIn({"conflict": ["optical", "other"]}, result["issues"])
        self.assertIn({"capability": "ppg", "providers": ["optical", "other"]}, result["issues"])

    def test_build_cycle_is_separate_from_init_cycle(self):
        skill = "embedded-module-manager"
        data = self.sample(skill)
        data["modules"]["bus"]["requires"] = ["spo2"]
        self.assertEqual(self.run_case(skill, data)["issues"], [])
        data["modules"]["bus"]["after"] = ["spo2"]
        cycle = self.run_case(skill, data)["issues"][0]["cycle"]
        self.assertEqual(cycle[0], cycle[-1])
        self.assertEqual(set(cycle), {"bus", "optical", "spo2"})
        data["modules"]["bus"]["after"] = ["typo"]
        self.run_case(skill, data, error=True)

    def test_timeout_never_releases_a_busy_buffer(self):
        skill = "embedded-port-contract"
        result = self.run_case(skill)
        self.assertEqual(result["issues"], [{"index": 7, "token": "frame-1", "reason": "late_event"}])
        self.assertEqual(result["completed"], ["frame-1"])
        self.assertEqual(result["active"]["frame-2"]["buffer"], "A")
        data = self.sample(skill)
        del data["events"][3]
        result = self.run_case(skill, data)
        self.assertEqual([e["reason"] for e in result["issues"]],
                         ["premature_complete", "buffer_busy", "premature_complete"])
        self.assertTrue(result["active"]["frame-1"]["cancel"])
        self.assertFalse(result["completed"])
        data["events"][1]["event"] = "bad"
        self.run_case(skill, data, error=True)

    def test_sdk_contract_changes_and_unknowns(self):
        skill = "embedded-sdk-adapter"
        result = self.run_case(skill)
        self.assertEqual((result["before"], result["after"]), ("A", "B"))
        self.assertEqual(result["removed"], ["stop"])
        self.assertEqual(result["added"], ["abort"])
        self.assertEqual(result["unknown"], {"send": ["context"]})
        self.assertEqual(set(result["changed"]["send"]), {"unit", "completion", "lifetime"})
        data = self.sample(skill)
        data["after"]["operations"] = data["before"]["operations"]
        result = self.run_case(skill, data)
        self.assertEqual(result["same_fields"], ["send"])
        self.assertEqual(len(result["unknown"]["stop"]), 6)
        data["before"]["operations"]["send"]["typo"] = "bad"
        self.run_case(skill, data, error=True)

    def test_fifo_deadline_rounding_and_sustained_rate(self):
        skill = "embedded-peripheral-drivers"
        result = self.run_case(skill)
        self.assertEqual(result["deadline_us"], 15000)
        self.assertEqual(result["first_margin"], -1)
        self.assertFalse(result["first_within_budget"])
        self.assertTrue(result["sustained_headroom"])
        data = self.sample(skill)
        data.update(first_us=15000, batch=4)
        result = self.run_case(skill, data)
        self.assertEqual(result["first_margin"], 0)
        self.assertTrue(result["first_within_budget"])
        self.assertFalse(result["sustained_headroom"])
        data["rate_hz"] = 0
        self.run_case(skill, data, error=True)

    def test_unsigned_multiply_and_slice_edges(self):
        skill = "embedded-c-runtime"
        self.assertEqual(self.run_case(skill), [
            {"result": "fits", "span": [8, 32]}, {"result": "multiply_overflow"},
            {"result": "misaligned"}])
        data = self.sample(skill)
        data["requests"] = [{"offset": offset, "count": count, "width": 1}
                            for offset, count in ((32, 0), (32, 1), (33, 0), (0, 2**32))]
        self.assertEqual([x["result"] for x in self.run_case(skill, data)],
                         ["fits", "exceeds_buffer", "offset_outside", "unrepresentable"])
        data["requests"][0]["count"] = -1
        self.run_case(skill, data, error=True)

    def test_nm_duplicate_symbols_and_missing_sizes(self):
        skill = "embedded-c-build"
        result = self.run_case(skill)
        self.assertEqual(result["changed"]["optical_read"]["delta"], 8)
        self.assertEqual(result["ambiguous"], {"scratch": [1, 2]})
        self.assertEqual(result["unmeasured"], {"end_text": 2})
        self.assertEqual(result["added"], ["spo2_step"])
        self.assertEqual(result["removed"], ["heart_step"])
        result = self.run_case(skill, b"0000 20 T optical_read\r\n")
        self.assertEqual(result["same"], ["optical_read"])
        self.run_case(skill, b"invalid 20 T a", error=True)

    def test_cargo_preserves_multiple_routes_and_host_tools(self):
        skill = "embedded-rust-runtime"
        paths = self.run_case(skill)["candidates"]
        self.assertEqual({p["scope"] for p in paths}, {"normal", "build", "dev", "proc-macro"})
        codec = {p["scope"]: p for p in paths if p["path"][-1] == "codec"}
        self.assertEqual(codec["normal"]["path"], ["watch", "screen", "codec"])
        self.assertEqual(codec["normal"]["conditions"], [None, 'cfg(target_os = "none")'])
        self.assertEqual(codec["build"]["path"], ["watch", "tool", "codec"])
        data = self.sample(skill)
        data["resolve"]["root"] = None
        self.run_case(skill, data, error=True)
        options = ["--root", "screen", "--feature", "alloc"]
        hit, = self.run_case(skill, data, options=options)["candidates"]
        self.assertEqual(hit["path"], ["screen"])
        data["resolve"]["nodes"][1]["deps"][0]["dep_kinds"] = []
        self.run_case(skill, data, options=options, error=True)

    def test_preprocessor_zero_aliases_and_unknowns(self):
        skill = "jieli-sdk-analysis"
        values = self.run_case(skill)
        self.assertEqual(values["TCFG_HRSENSOR_CONFIG_ENABLE"]["state"], "zero")
        self.assertEqual(values["TCFG_SPORT_HEALTH_HEART_RATE"]["state"], "one")
        data = b"#define A B\r\n#define B A\r\n#define F(x) (x)\r\n#define E (1+0)\r\n"
        options = ["--macro", "A", "--macro", "F", "--macro", "E", "--macro", "M"]
        result = self.run_case(skill, data, options=options)
        self.assertEqual(result["M"]["state"], "absent")
        for name in ("A", "F", "E"):
            self.assertEqual(result[name]["state"], "unknown")
        self.run_case(skill, data + b"#define A 1\n", error=True)

    def test_app_layout_offset_and_corruption(self):
        skill = "jieli-build"
        result = self.run_case(skill)
        self.assertTrue(result["matches"])
        self.assertEqual([x["offset"] for x in result["parts"]], [0, 8, 24, 33, 36])
        original = (self.folder(skill) / "assets/examples/mock-app.bin").read_bytes()
        changed = original[:8] + b"\xff" + original[9:]
        path = self.work / "changed.bin"
        for image, failed in ((original + b"!", []), (original[:-1], ["data.bin"]),
                              (changed, ["pmc_code.bin"])):
            with self.subTest(size=len(image)):
                path.write_bytes(image)
                report = self.run_case(skill, options=["--app", str(path)])
                self.assertFalse(report["matches"])
                self.assertEqual([x["name"] for x in report["parts"] if not x["match"]], failed)
                self.assertEqual(path.read_bytes(), image)
        data = self.sample(skill)
        data["parts"][0]["sha256"] = "invalid"
        self.run_case(skill, data, error=True)

    def test_only_empty_parts_cannot_establish_a_valid_application(self):
        skill = "jieli-build"
        data = self.sample(skill)
        data["parts"] = [data["parts"][-1]]
        path = self.work / "empty.bin"
        path.write_bytes(b"")
        self.run_case(skill, data, options=["--app", str(path)], error=True)


if __name__ == "__main__":
    unittest.main()
