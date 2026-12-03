"""Exercise the public CLI with a legacy project and untrusted record content."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ProjectRecords(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.project = self.root / "project"

    def cli(self, script, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts" / script), *map(str, args)],
            capture_output=True, text=True, check=False,
        )

    def init(self):
        call = self.cli("builder.py", "init", self.project, "--name", "Example")
        self.assertEqual(call.returncode, 0, call.stderr)

    def snapshot(self):
        return {p.relative_to(self.project): p.read_bytes()
                for p in self.project.rglob("*") if p.is_file()}

    def test_legacy_upgrade_without_docs_is_repeatable_and_preserves_marker(self):
        self.project.mkdir()
        marker = self.project / "project.json"
        marker.write_bytes(b'{ "name": "Legacy", "custom": true }\n')
        self.assertFalse((self.project / "docs").exists())
        result = self.cli("builder.py", "upgrade", self.project)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.project / "docs/communication-contract.json").is_file())
        self.assertFalse((self.project / "docs/brief.md").exists())
        after = self.snapshot()
        self.assertEqual(after[Path("project.json")], b'{ "name": "Legacy", "custom": true }\n')
        repeat = self.cli("builder.py", "upgrade", self.project)
        self.assertEqual(repeat.returncode, 0, repeat.stderr)
        self.assertEqual(self.snapshot(), after)

    def test_two_upgrades_keep_manually_edited_records_byte_for_byte(self):
        self.init()
        edits = {
            "registry/agents.json": b'[ { "agent_id": "support", "owner": "Human" } ]\n',
            "workflows/catalog.json": b'[{"workflow_id":"triage","owner_agent_id":"support"}]\n',
            "tasks/todo.json": b'{ "revision": 8, "tasks": [], "custom": "preserve spacing" }\n',
        }
        for name in ("docs/communication-contract.json", "docs/task-tracking.json"):
            original = json.loads((self.project / name).read_text())
            edits[name] = (json.dumps({**original, "manual_note": "keep"}, indent=4) + "\n").encode()
        for path, data in edits.items():
            (self.project / path).write_bytes(data)
        before = self.snapshot()
        for _ in range(2):
            result = self.cli("builder.py", "upgrade", self.project)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.snapshot(), before)
        result = self.cli("builder.py", "validate", self.project)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_validate_reports_missing_v2_and_bad_json_without_writes(self):
        self.init()
        (self.project / "registry/agents.json").unlink()
        (self.project / "workflows/catalog.json").write_text("[{")
        (self.project / "docs/communication-contract.json").write_text("[]")
        before = self.snapshot()
        call = self.cli("builder.py", "validate", self.project)
        self.assertEqual(call.returncode, 1, call.stderr)
        for expected in ("registry/agents.json: missing", "workflows/catalog.json: cannot read JSON",
                         "docs/communication-contract.json: expected a JSON object"):
            self.assertIn(expected, call.stderr)
        self.assertNotIn("Traceback", call.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_validate_flags_bad_ids_references_and_task_fields(self):
        self.init()
        (self.project / "registry/agents.json").write_text('[{"agent_id":"a"},{"agent_id":"a"}]')
        (self.project / "workflows/catalog.json").write_text('[{"workflow_id":"w","owner_agent_id":"other"}]')
        (self.project / "tasks/todo.json").write_text('{"revision":true,"tasks":[{"task_id":"x","status":[]}]}')
        call = self.cli("builder.py", "validate", self.project)
        self.assertEqual(call.returncode, 1)
        for expected in ("duplicate agent_id", "unknown agent 'other'", "nonnegative integer", "invalid task status"):
            self.assertIn(expected, call.stderr)

    def tracker(self, source):
        (self.project / "docs/task-tracking.json").write_text(
            json.dumps({"mode": "local", "source_of_truth": source}),
        )

    def update_task(self):
        return self.cli("tasks.py", self.project, "--task-id", "T1", "--title", "Triage",
                        "--owner", "support", "--status", "todo", "--expected-revision", "0")

    def test_configured_task_file_is_validated_and_updated_not_default(self):
        self.init()
        target = self.project / "docs/support-tasks.json"
        target.write_text('{"revision":0,"tasks":[]}')
        old = (self.project / "tasks/todo.json").read_bytes()
        self.tracker("docs/support-tasks.json")
        result = self.update_task()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(target.read_text())["revision"], 1)
        self.assertEqual((self.project / "tasks/todo.json").read_bytes(), old)
        self.assertFalse((target.parent / ".write.lock").exists())
        result = self.cli("builder.py", "validate", self.project)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_invalid_task_paths_never_fall_back_to_default(self):
        self.init()
        old = (self.project / "tasks/todo.json").read_bytes()
        for source in ("../external.json", "/tmp/external.json", r"C:\external.json",
                       "registry/agents.json", "docs/missing.json"):
            with self.subTest(source=source):
                self.tracker(source)
                self.assertNotEqual(self.update_task().returncode, 0)
                self.assertEqual(self.cli("builder.py", "validate", self.project).returncode, 1)
                self.assertEqual((self.project / "tasks/todo.json").read_bytes(), old)

    def test_tracker_refuses_link_to_external_target(self):
        self.init()
        outside = self.root / "external.json"
        old = b'{"revision":0,"tasks":[]}'
        outside.write_bytes(old)
        try:
            (self.project / "tasks/link.json").symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.tracker("tasks/link.json")
        self.assertNotEqual(self.update_task().returncode, 0)
        self.assertEqual(outside.read_bytes(), old)
