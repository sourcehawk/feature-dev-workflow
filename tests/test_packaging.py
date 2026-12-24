"""Check the files a user gets on each supported host."""

import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS = {
    path.name: path / "SKILL.md"
    for path in (ROOT / "skills").iterdir()
    if path.is_dir() and not path.name.startswith(".")
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class PackagingTests(unittest.TestCase):
    def test_marketplaces_install_same_release_from_repo_root(self):
        claude = read_json(".claude-plugin/plugin.json")
        codex = read_json(".codex-plugin/plugin.json")
        self.assertEqual(claude["name"], "feature-dev-workflow")
        for field in ("name", "version", "repository", "description"):
            self.assertTrue(claude[field])
            self.assertEqual(claude[field], codex[field], field)
        self.assertEqual(codex["skills"], "./skills/")
        for path, source in (
            (".claude-plugin/marketplace.json", "./"),
            (".agents/plugins/marketplace.json", {"source": "local", "path": "./"}),
        ):
            with self.subTest(path=path):
                catalog = read_json(path)
                self.assertEqual(catalog["name"], claude["name"])
                entries = [p for p in catalog["plugins"] if p["name"] == claude["name"]]
                self.assertEqual([p["source"] for p in entries], [source])

    def test_google_manifests_match_the_claude_release(self):
        claude = read_json(".claude-plugin/plugin.json")
        for path in (".antigravity-plugin/plugin.json", "gemini-extension.json"):
            with self.subTest(path=path):
                manifest = read_json(path)
                for field in ("name", "version", "repository", "description"):
                    self.assertEqual(claude[field], manifest[field], field)

    def test_discovered_skills_match_user_instructions(self):
        self.assertTrue(SKILLS)
        user = (ROOT / "templates/user.md").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r"feature-dev-workflow:([\w-]+)", user)), set(SKILLS))
        for name, path in SKILLS.items():
            with self.subTest(skill=name):
                text = path.read_text(encoding="utf-8")
                header = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
                self.assertIsNotNone(header, "missing frontmatter delimiters")
                self.assertIn(f"name: {name}", header[1].splitlines())
                self.assertRegex(header[1], r"(?m)^description:\s+Use\b")

    def test_resources_are_relative_to_the_owning_skill(self):
        for name, skill in SKILLS.items():
            with self.subTest(skill=name):
                bundled = {
                    file.relative_to(skill.parent).as_posix()
                    for folder in ("templates", "scripts")
                    for file in (skill.parent / folder).glob("*")
                    if file.is_file()
                }
                text = skill.read_text(encoding="utf-8")
                references = re.findall(r"`((?:templates|scripts)/[^`\n]+)`", text)
                self.assertEqual(set(references), bundled)

    def test_skill_and_resource_links_resolve(self):
        files = [ROOT / "README.md", ROOT / "templates/project.md", ROOT / "templates/user.md"]
        files.extend((ROOT / "skills").rglob("*.md"))
        for path in files:
            text = path.read_text(encoding="utf-8")
            for name in re.findall(r"feature-dev-workflow:([\w-]+)", text):
                self.assertIn(name, SKILLS, str(path))
            self.assertNotRegex(text, r"\b\w+_PLUGIN_ROOT\b", str(path))
            for link in re.findall(r'\]\((templates/[^)]+)\)', text):
                self.assertTrue((path.parent / link).is_file(), f"{path}: {link}")
