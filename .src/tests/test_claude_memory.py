from __future__ import annotations

import stat

from support import RepoFieldbookTestCase


START = b"<!-- repo-fieldbook:auto-memory:start -->"
END = b"<!-- repo-fieldbook:auto-memory:end -->"


class ClaudeMemoryTests(RepoFieldbookTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.config = self.case_root / "claude-config"
        project_key = str(self.project).translate(str.maketrans({char: "-" for char in ":/\\_"}))
        self.memory = self.config / "projects" / project_key / "memory" / "MEMORY.md"
        self.memory.parent.mkdir(parents=True)

    def refresh(self, event: str):
        return self.run_script(
            "maintain-auto-memory.sh", "--client", "claude", "--event", event,
            check=False, extra_env={"CLAUDE_CONFIG_DIR": str(self.config)},
        )

    def test_malformed_markers_are_rejected_without_changing_user_memory(self) -> None:
        note = b"User-authored memory\r\n"
        cases = {
            "missing end": START + b"\r\n" + note,
            "missing start": note + END + b"\r\n",
            "reversed": END + b"\r\n" + note + START + b"\r\n",
            "duplicate": START + b"\r\n" + END + b"\r\n" + note + START + b"\r\n" + END + b"\r\n",
            "inline": b"Quoted marker " + START + b"\r\n" + note + END + b"\r\n",
        }
        for name, contents in cases.items():
            with self.subTest(name=name):
                self.memory.write_bytes(contents)
                previous = self.memory.stat().st_mtime_ns
                for event in ("install", "doctor"):
                    result = self.refresh(event)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Claude auto memory was not updated", result.stderr)
                    self.assertEqual(self.memory.read_bytes(), contents)
                    self.assertEqual(self.memory.stat().st_mtime_ns, previous)

    def test_valid_update_preserves_user_bytes_mode_and_is_idempotent(self) -> None:
        prefix = b"User notes \xc3\xa9\r\n\r\n"
        suffix = b"\r\nMore user notes"
        self.memory.write_bytes(prefix + START + b"\r\nOld route\r\n" + END + b"\r\n" + suffix)
        self.memory.chmod(0o640)

        result = self.refresh("install")
        self.assertEqual(result.returncode, 0, result.stderr)
        updated = self.memory.read_bytes()
        self.assertTrue(updated.startswith(prefix + START + b"\r\n## RepoFieldbook\r\n"))
        self.assertTrue(updated.endswith(END + b"\r\n" + suffix))
        self.assertNotIn(b"Old route", updated)
        self.assertNotIn(b"\n", updated.replace(b"\r\n", b""))
        self.assertEqual(stat.S_IMODE(self.memory.stat().st_mode), 0o640)
        modified = self.memory.stat().st_mtime_ns

        result = self.refresh("doctor")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("auto memory unchanged", result.stdout)
        self.assertEqual(self.memory.read_bytes(), updated)
        self.assertEqual(self.memory.stat().st_mtime_ns, modified)
