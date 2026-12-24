"""Exercise the real CLI using disposable projects without device access."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
LOCK = "embedded-skills.lock.json"


class SkillsTest(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.base = Path(workspace.name)
        self.project = self.base / "中文 Project"
        self.project.mkdir()
        self.dest = self.project / ".agents/skills"

    def run_cli(self, *args, root=ROOT, success=True):
        result = subprocess.run(
            [sys.executable, "-B", str(root / "tools/skills.py"), *args],
            capture_output=True, text=True, cwd=self.base, timeout=15,
        )
        self.assertEqual(result.returncode, 0 if success else 1, result)
        return result

    def copy_profile(self, name="jieli-br33", success=True):
        return self.run_cli("install", name, "--project", self.project, "--apply", success=success)

    def test_selections(self):
        self.run_cli("check")
        profiles = {key: set(self.run_cli("list", key).stdout.splitlines())
                    for key in ("common", "rust", "c", "jieli-br33")}
        self.assertEqual(len(profiles["common"]), 10)
        self.assertEqual(profiles["rust"], profiles["common"] | {"embedded-rust-runtime"})
        self.assertEqual(profiles["c"], profiles["common"] | {"embedded-c-runtime", "embedded-c-build"})
        self.assertEqual(profiles["jieli-br33"],
                         profiles["c"] | {"jieli-sdk-analysis", "jieli-build"})
        self.assertNotIn("jieli-build", profiles["rust"])
        self.assertNotIn("embedded-rust-runtime", profiles["jieli-br33"])

    def test_preview_and_invalid_inputs_do_not_write(self):
        self.run_cli("install", "jieli-br33", "--project", self.project)
        self.copy_profile("typo", success=False)
        absent = self.base / "absent"
        self.run_cli("install", "common", "--project", absent, "--apply", success=False)
        self.assertFalse(absent.exists())
        self.assertEqual(list(self.project.iterdir()), [])

    def test_all_profiles_match_advertised_files(self):
        for name in ("common", "c", "rust", "jieli-br33"):
            with self.subTest(profile=name):
                project = self.project / name
                project.mkdir()
                advertised = set(self.run_cli("list", name).stdout.splitlines())
                self.run_cli("install", name, "--project", project, "--apply")
                files = (project / ".agents/skills").glob("*/SKILL.md")
                actual = {p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in files}
                self.assertEqual(set(actual), advertised)
                lock = json.loads((project / LOCK).read_bytes())
                self.assertEqual(lock["profile"], name)
                self.assertEqual(lock["sha256"], actual)
                self.assertEqual(lock["format"], 2)
                dest = project / ".agents/skills"
                expected = {}
                for skill in (ROOT / "skills").rglob("SKILL.md"):
                    if skill.parent.name not in advertised:
                        continue
                    for path in skill.parent.rglob("*"):
                        if path.is_file() and path != skill:
                            key = path.relative_to(skill.parent.parent).as_posix()
                            expected[key] = hashlib.sha256(path.read_bytes()).hexdigest()
                installed = {p.relative_to(dest).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                             for p in dest.rglob("*") if p.is_file() and p.name != "SKILL.md"}
                self.assertEqual(installed, expected)
                self.assertEqual(lock["resources"], expected)
                self.run_cli("verify", name, "--project", project)

    def test_content_digest_repeat_and_missing_skill_repair(self):
        existing = self.dest / "other/SKILL.md"
        existing.parent.mkdir(parents=True)
        existing.write_bytes(b"local")
        self.copy_profile()
        lock_path = self.project / LOCK
        lock = json.loads(lock_path.read_bytes())
        self.assertEqual(lock["profile"], "jieli-br33")
        self.assertEqual(len(lock["sha256"]), 14)
        sources = {p.parent.name: p for p in (ROOT / "skills").rglob("SKILL.md")}
        for name, digest in lock["sha256"].items():
            saved = (self.dest / name / "SKILL.md").read_bytes()
            self.assertEqual(saved, sources[name].read_bytes())
            self.assertEqual(hashlib.sha256(saved).hexdigest(), digest)
        before = {p: p.stat().st_mtime_ns for p in self.project.rglob("*") if p.is_file()}
        self.copy_profile()
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in before})
        shutil.rmtree(self.dest / "jieli-build")
        self.copy_profile()
        self.assertEqual((self.dest / "jieli-build/SKILL.md").read_bytes(),
                         sources["jieli-build"].read_bytes())
        self.assertEqual(existing.read_bytes(), b"local")

    def test_conflict_stops_whole_preflight(self):
        old = self.dest / "jieli-sdk-analysis/SKILL.md"
        old.parent.mkdir(parents=True)
        old.write_bytes(b"project specific")
        self.copy_profile(success=False)
        self.assertEqual(old.read_bytes(), b"project specific")
        self.assertEqual(list(self.dest.iterdir()), [old.parent])
        self.assertFalse((self.project / LOCK).exists())

    def test_modified_copy_and_profile_change(self):
        self.copy_profile("common")
        baseline = (self.project / LOCK).read_bytes()
        self.copy_profile("rust", success=False)
        self.assertFalse((self.dest / "embedded-rust-runtime").exists())
        local = self.dest / "embedded-verification/SKILL.md"
        local.write_bytes(b"custom")
        self.copy_profile("common", success=False)
        self.assertEqual(local.read_bytes(), b"custom")
        self.assertEqual((self.project / LOCK).read_bytes(), baseline)

    def test_extra_resources_in_same_skill_are_not_adopted(self):
        existing = self.dest / "embedded-verification/scripts"
        existing.mkdir(parents=True)
        self.copy_profile(success=False)
        self.assertFalse((existing.parent / "SKILL.md").exists())

    def test_link_escape_refused(self):
        outside = self.base / "outside"
        outside.mkdir()
        try:
            (self.project / ".agents").symlink_to(outside, target_is_directory=True)
        except (NotImplementedError, OSError) as exc:
            self.skipTest(str(exc))
        self.copy_profile(success=False)
        self.assertEqual(list(outside.iterdir()), [])

    def test_invalid_source_cannot_be_installed(self):
        fixture = self.base / "source"
        for folder in ("profiles", "tools", "skills"):
            shutil.copytree(ROOT / folder, fixture / folder)
        bad = fixture / "skills/c/embedded-c-runtime/SKILL.md"
        bad.write_bytes(b"---\nname: invalid\n---\n")
        self.run_cli("install", "c", "--project", self.project, "--apply",
                     root=fixture, success=False)
        self.assertEqual(list(self.project.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
