"""Check what users can discover and copy from this checkout, without a network."""

import hashlib
from pathlib import Path
import re
import unittest

from tools.skills import catalog

ROOT = Path(__file__).resolve().parents[1]


class RepositoryTest(unittest.TestCase):
    def test_apache_license(self):
        # Unmodified https://www.apache.org/licenses/LICENSE-2.0.txt (LF)
        digest = hashlib.sha256((ROOT / "LICENSE").read_bytes()).hexdigest()
        self.assertEqual(digest, "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30")

    def test_readme_profiles(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| `([a-z0-9-]+)` \| (\d+) \| (\d+) \|", readme, re.MULTILINE)
        expected = [(name, str(len(entries)), str(1 + sum(map(len, entries.values()))))
                    for name, entries in catalog(ROOT).items()]
        self.assertCountEqual(rows, expected, "README profile counts must match the catalog")

    def test_readme_skills_and_links(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        links = re.findall(r"\[([^\[\]]+)\]\(([^)]+)\)", readme)
        index = [(name, href) for name, href in links if href.startswith("skills/")]
        expected = [(p.parent.name, p.relative_to(ROOT).as_posix())
                    for p in (ROOT / "skills").rglob("SKILL.md")]
        self.assertCountEqual(index, expected, "List each skill once with its matching path")
        local = [href.split("#")[0] for _, href in links
                 if not href.startswith(("https://", "http://", "#"))]
        self.assertIn("LICENSE", local)
        self.assertIn(".github/workflows/ci.yml", local)
        for href in local:
            with self.subTest(href=href):
                self.assertTrue((ROOT / href).is_file(), f"Broken README link: {href}")


if __name__ == "__main__":
    unittest.main()
