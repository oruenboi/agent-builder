"""Test the supported exporter command, not the behaviour of a hosted model."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class HostExportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def run_export(self, host, dest):
        return subprocess.run([sys.executable, str(ROOT / "scripts/export_host.py"), host, str(dest)],
                              capture_output=True, text=True, check=False)

    def bundle(self, host, dirname=None):
        dest = self.work / (dirname or host)
        result = self.run_export(host, dest)
        self.assertEqual(result.returncode, 0, result.stderr)
        return dest

    def test_same_builder_and_case_exported_for_all_hosts(self):
        packages = [self.bundle(host) for host in ("codex", "hermes", "grok-bot")]
        for path in ("builder/AGENTS.md", "builder/docs/method.md", "smoke/case.json", "smoke/REFERENCE.md"):
            self.assertEqual(len({(d / path).read_bytes() for d in packages}), 1)
        checks = json.loads((packages[0] / "smoke/case.json").read_text())["checks"]
        self.assertTrue(any("human" in item for item in checks))
        self.assertTrue(any("unsent" in item for item in checks))

    def test_hermes_contains_native_files_without_override_or_profiles(self):
        dest = self.bundle("hermes")
        self.assertTrue((dest / "builder/.agents/skills/builder-workspace/SKILL.md").is_file())
        self.assertTrue((dest / "smoke/.agents/skills/support-triage/SKILL.md").is_file())
        for pattern in (".hermes.md", ".hermes", "AGENTS.override.md", ".env*", ".git", "registry"):
            self.assertFalse(list(dest.rglob(pattern)), pattern)

    def test_grok_preserves_skill_text_and_keeps_native_setup_manual(self):
        dest = self.bundle("grok-bot")
        skills = sorted((dest / "grok-bot/skills").glob("*.md"))
        self.assertEqual(len(skills), 10)
        for f in skills:
            self.assertEqual(f.read_bytes(),
                             (dest / "builder/.agents/skills" / f.stem / "SKILL.md").read_bytes())
        self.assertIn("proposed change", (dest / "grok-bot/BUILD-BOT-ROLE.md").read_text())
        self.assertFalse((dest / "smoke/.agents").exists())

    def test_manifest_covers_every_file_and_is_deterministic(self):
        first = self.bundle("hermes", "first")
        second = self.bundle("hermes", "second")
        self.assertEqual((first / "manifest.json").read_bytes(), (second / "manifest.json").read_bytes())
        manifest = json.loads((first / "manifest.json").read_text())
        actual = {p.relative_to(first).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in first.rglob("*") if p.is_file() and p != first / "manifest.json"}
        self.assertEqual(manifest["files"], actual)
        self.assertFalse(manifest["runtime_verified"])

    def test_export_does_not_modify_existing_destination(self):
        dest = self.bundle("codex")
        existing = dest / "README.md"
        existing.write_bytes(b"manual edit")
        result = self.run_export("grok-bot", dest)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(existing.read_bytes(), b"manual edit")
        self.assertFalse((dest / "grok-bot").exists())

    def test_canonical_builder_cli_runs_from_exported_package(self):
        for host in ("codex", "hermes", "grok-bot"):
            package = self.bundle(host)
            target = package / "new"
            cli = [sys.executable, str(package / "builder/scripts/builder.py")]
            result = subprocess.run(cli + ["init", str(target), "--name", "Example"],
                                    capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run(cli + ["validate", str(target)], capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_no_opt_in_to_external_actions_exists_in_export_cli(self):
        result = self.run_export("grok-build", self.work / "invalid")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.work / "invalid").exists())
