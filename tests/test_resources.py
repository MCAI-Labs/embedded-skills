"""Distribution tests exercise the CLI from outside both source and project."""

from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import skills


ROOT = Path(__file__).resolve().parents[1]
NAME = "embedded-verification"
REF = "references/region-budget.md"
SCRIPT = "scripts/region_budget.py"
SAMPLE = "assets/examples/region-budget.json"


class ResourceTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.project = self.base / "项目 A"
        self.project.mkdir()
        self.repo = self.base / "repo"
        for folder in ("tools", "profiles", "skills"):
            shutil.copytree(ROOT / folder, self.repo / folder)
        self.src = self.repo / "skills/common" / NAME
        self.dest = self.project / ".agents/skills" / NAME
        self.lock = self.project / skills.LOCK

    def cli(self, *args, status=0):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(self.repo / "tools/skills.py"), *args],
            encoding="utf-8", capture_output=True, cwd=self.base, timeout=15,
        )
        self.assertEqual(result.returncode, status, result)
        return result

    def install(self, status=0):
        return self.cli("install", "common", "--project", self.project, "--apply", status=status)

    def verify(self, status=0):
        return self.cli("verify", "common", "--project", self.project, status=status)

    def test_discovery_and_show_read_only_the_requested_resource(self):
        opened = []
        real_open = Path.open

        def track(path, *args, **kwargs):
            if path.is_relative_to(self.repo / "skills"):
                opened.append(path)
            return real_open(path, *args, **kwargs)

        with patch.object(Path, "open", track), redirect_stdout(io.StringIO()):
            profiles = skills.catalog(self.repo)
            skills.inspect_skill(profiles, NAME)
            self.assertEqual(opened, [])
            skills.inspect_skill(profiles, NAME, REF)
            self.assertEqual(opened, [self.src / REF])
            skills.inspect_skill(profiles, NAME, "SKILL.md")
            self.assertEqual(opened, [self.src / REF, self.src / "SKILL.md"])
        paths = self.cli("resources", NAME).stdout.splitlines()
        self.assertTrue({"SKILL.md", REF, SAMPLE, SCRIPT}.issubset(paths))
        for rel in (REF, SCRIPT, SAMPLE):
            self.assertEqual(self.cli("show", NAME, rel).stdout,
                             (self.src / rel).read_text(encoding="utf-8"))
        self.assertEqual(self.cli("show", NAME).stdout,
                         (self.src / "SKILL.md").read_text(encoding="utf-8"))

    def test_binary_nested_assets_and_read_limits(self):
        rel = "assets/nested/数据 file.bin"
        raw = bytes(range(256)) * 1100 + b"\0\r\n"
        source = self.src / rel
        source.parent.mkdir()
        source.write_bytes(raw)
        self.cli("check")
        for arg in (rel, "../../profiles/catalog.json", str(source), "absent.md"):
            self.assertEqual(self.cli("show", NAME, arg, status=1).stdout, "")
        self.cli("resources", "does-not-exist", status=1)
        self.cli("install", "common", "--project", self.project)
        self.assertEqual(list(self.project.iterdir()), [])
        self.install()
        self.assertEqual((self.dest / rel).read_bytes(), raw)
        lock = json.loads(self.lock.read_bytes())
        self.assertEqual(lock["resources"][NAME + "/" + rel], hashlib.sha256(raw).hexdigest())
        self.verify()
        (self.dest / rel).write_bytes(raw + b"x")
        self.verify(status=1)

    def test_no_implicit_script_execution_or_unselected_skills(self):
        sentinel = self.base / "executed"
        script = self.src / "scripts/side_effect.py"
        script.write_text("from pathlib import Path\nPath(%r).touch()\n" % str(sentinel),
                          encoding="utf-8")
        self.cli("show", NAME, "scripts/side_effect.py")
        self.cli("check")
        self.install()
        self.verify()
        self.assertTrue((self.dest / "scripts/side_effect.py").is_file())
        self.assertFalse(sentinel.exists())
        self.assertFalse((self.dest.parent / "jieli-build").exists())

    def test_links_syntax_and_skill_boundary(self):
        for rel, data in ((REF, "[missing](../assets/missing.json)"),
                          (REF, "[outside](%2e%2e/%2e%2e/other/SKILL.md)"),
                          (SCRIPT, "def not_valid(:"),
                          ("other.txt", "extra"),
                          ("assets/nested/SKILL.md", "shadow")):
            with self.subTest(rel=rel, data=data):
                path = self.src / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                previous = path.read_bytes() if path.exists() else None
                path.write_text(data, encoding="utf-8")
                self.cli("check", status=1)
                self.install(status=1)
                self.assertEqual(list(self.project.iterdir()), [])
                if previous is None:
                    path.unlink()
                else:
                    path.write_bytes(previous)

    def test_crlf_metadata_keeps_original_bytes_and_digest(self):
        entry = self.src / "SKILL.md"
        raw = entry.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8")
        entry.write_bytes(raw)
        self.cli("check")
        self.install()
        self.verify()
        self.assertEqual((self.dest / "SKILL.md").read_bytes(), raw)
        self.assertEqual(json.loads(self.lock.read_bytes())["sha256"][NAME],
                         hashlib.sha256(raw).hexdigest())

    def test_transitive_discovery(self):
        entry = self.src / "SKILL.md"
        entry.write_text("---\nname: embedded-verification\ndescription: Check memory\n---\n\n"
                         "# Budget\n[Guide](references/parent.md)\n", encoding="utf-8")
        (self.src / "references/parent.md").write_text(
            "[Follow](other.md)", encoding="utf-8")
        child = self.src / "references/other.md"
        child.write_text("[Back](parent.md)", encoding="utf-8")
        self.cli("check", status=1)
        child.write_text("[Back](parent.md)\n[Details](region-budget.md)", encoding="utf-8")
        self.cli("check")
        self.install()
        self.assertTrue((self.dest / "references/other.md").is_file())

    def test_verify_then_repair_and_reject_edits(self):
        self.verify(status=1)
        self.assertEqual(list(self.project.iterdir()), [])
        self.install()
        lock = self.lock.read_bytes()
        (self.dest / SAMPLE).unlink()
        self.verify(status=1)
        self.assertFalse((self.dest / SAMPLE).exists())
        self.install()
        self.verify()
        self.assertEqual(self.lock.read_bytes(), lock)
        (self.dest / SCRIPT).write_bytes(b"local change")
        (self.dest / SAMPLE).unlink()
        self.install(status=1)
        self.verify(status=1)
        self.assertFalse((self.dest / SAMPLE).exists())
        self.assertEqual((self.dest / SCRIPT).read_bytes(), b"local change")
        self.assertEqual(self.lock.read_bytes(), lock)

    def test_foreign_resource_and_lock_tampering(self):
        self.install()
        extra = self.dest / "assets/examples/private.txt"
        extra.write_bytes(b"keep")
        self.verify(status=1)
        self.install(status=1)
        self.assertEqual(extra.read_bytes(), b"keep")
        extra.unlink()
        self.lock.write_bytes(b"{}")
        self.verify(status=1)
        self.install(status=1)
        self.assertEqual(self.lock.read_bytes(), b"{}")

    def test_legacy_profile_and_upgrade_conflict(self):
        # Reproduce a v1 single-file catalog without skills containing resources.
        group = self.repo / "skills/plain/legacy"
        group.mkdir(parents=True)
        content = b"---\nname: legacy\ndescription: Read data\n---\n\n# Legacy\nExample\n"
        (group / "SKILL.md").write_bytes(content)
        profiles = self.repo / "profiles/catalog.json"
        profiles.write_text(json.dumps(dict(json.loads(profiles.read_bytes()), plain=["plain"])))
        old = {"format": 1, "profile": "plain", "sha256": {"legacy": hashlib.sha256(content).hexdigest()}}
        legacy = (json.dumps(old, indent=2, sort_keys=True) + "\n").encode()
        self.cli("install", "plain", "--project", self.project, "--apply")
        self.assertEqual(self.lock.read_bytes(), legacy)
        self.cli("verify", "plain", "--project", self.project)
        (group / "assets").mkdir()
        (group / "assets/file.bin").write_bytes(b"new")
        self.cli("install", "plain", "--project", self.project, "--apply", status=1)
        self.assertFalse((self.dest.parent / "legacy/assets").exists())
        self.assertEqual(self.lock.read_bytes(), legacy)

    def test_source_and_destination_link_escape(self):
        outside = self.base / "outside"
        outside.mkdir()
        source_link = self.src / "assets/link"
        try:
            source_link.symlink_to(outside, target_is_directory=True)
        except (NotImplementedError, OSError) as exc:
            self.skipTest(str(exc))
        self.cli("check", status=1)
        self.install(status=1)
        source_link.unlink()
        self.install()
        shutil.rmtree(self.dest / "assets/examples")
        (self.dest / "assets/examples").symlink_to(outside, target_is_directory=True)
        self.install(status=1)
        self.verify(status=1)
        self.assertEqual(list(outside.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
