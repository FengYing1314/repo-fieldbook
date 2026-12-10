from __future__ import annotations

import json
import subprocess

from support import RepoFieldbookTestCase, SCRIPTS_ROOT, hook_runtime, tree_snapshot, write_json, write_text


class CanonicalRuntimeTests(RepoFieldbookTestCase):
    def patch_payload(self, path):
        return {
            "cwd": str(self.project),
            "tool_name": "apply_patch",
            "tool_input": {"command": f"*** Begin Patch\n*** Update File: {path}\n*** End Patch"},
            "tool_response": {"success": True},
        }

    def test_session_uses_only_the_current_marker_name(self):
        data = self.project / ".repo-fieldbook"
        marker = data / ".state/pensieve-session-marker.json"
        write_json(marker, {"schema_version": 1, "initialized": True, "self_check_version": "1.4.0"})
        before = tree_snapshot(self.project)

        session = self.hook("codex", "session-start", {"cwd": str(self.project)})
        self.assertIn("initialization record is missing", json.loads(session.stdout)["systemMessage"])
        self.assertEqual(tree_snapshot(self.project), before)

        self.run_script("repo-fieldbook-session-marker.sh", "--client", "codex", "--mode", "record", "--event", "doctor")
        new_marker = data / ".state/repo-fieldbook-session-marker.json"
        result = json.loads(new_marker.read_text())
        self.assertFalse(result["initialized"])
        self.assertEqual(result["self_check_version"], "")
        self.assertEqual(json.loads(marker.read_text())["self_check_version"], "1.4.0")

    def test_hooks_ignore_the_old_directory_and_refresh_only_the_current_root(self):
        legacy = self.project / ".pensieve"
        (legacy / ".state").mkdir(parents=True)
        note = legacy / "knowledge/example/content.md"
        write_text(note, "# Existing Project Knowledge\n")
        before = tree_snapshot(self.project)
        for event in ("session-start", "subagent-start", "post-tool-use"):
            with self.subTest(event=event):
                result = self.hook("codex", event, self.patch_payload(note))
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, "")
        self.assertEqual(tree_snapshot(self.project), before)

        current = self.project / ".repo-fieldbook"
        (current / ".state").mkdir(parents=True)
        before = tree_snapshot(self.project)
        self.hook("codex", "post-tool-use", self.patch_payload(note))
        self.assertEqual(tree_snapshot(self.project), before)

        current_note = current / "knowledge/example/content.md"
        write_text(current_note, "# New Project Knowledge\n")
        self.hook("codex", "post-tool-use", self.patch_payload(current_note))
        self.assertTrue((current / ".state/repo-fieldbook-user-data-graph.md").is_file())

    def test_shell_and_hook_ignore_nested_old_directory(self):
        data = self.project / ".repo-fieldbook"
        data.mkdir()
        nested = self.project / "nested"
        (nested / ".pensieve").mkdir(parents=True)
        child = nested / "src"
        child.mkdir()
        environment = self.env()
        del environment["REPO_FIELDBOOK_PROJECT_ROOT"]

        shell = subprocess.run(
            ["bash", "-c", 'source "$1"; project_root; user_data_root; state_root', "repo-fieldbook", str(SCRIPTS_ROOT / "lib.sh")],
            cwd=child, env=environment, capture_output=True, text=True, check=True,
        )
        subagent = self.hook("codex", "subagent-start", {"cwd": str(child)})

        self.assertEqual(shell.stdout.splitlines(), [str(self.project), str(data), str(data / ".state")])
        self.assertEqual(hook_runtime.find_repo_fieldbook_project(child), self.project.resolve())
        context = json.loads(subagent.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn(".repo-fieldbook/", context)
        self.assertIn("read-only recall", context)
