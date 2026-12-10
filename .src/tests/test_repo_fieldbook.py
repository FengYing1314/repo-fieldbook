from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

from support import (
    RepoFieldbookTestCase,
    REPO_ROOT,
    SCRIPTS_ROOT,
    hook_runtime,
    repo_fieldbook_core,
    tree_snapshot,
    write_json,
    write_text,
)


class ProjectPathTests(RepoFieldbookTestCase):


    def test_unicode_nested_project_prefers_nearest_repo_fieldbook(self) -> None:
        outer = self.project
        inner = outer / "服务" / "支付"
        nested = inner / "src" / "模块"
        (outer / ".repo-fieldbook").mkdir()
        (inner / ".repo-fieldbook").mkdir(parents=True)
        nested.mkdir(parents=True)
        self.assertEqual(hook_runtime.find_repo_fieldbook_project(nested), inner.resolve())

    def test_non_git_project_root_falls_back_to_cwd(self) -> None:
        result = subprocess.run(
            [
                "bash",
                "-c",
                'source "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/lib.sh"; project_root "$PWD"',
            ],
            cwd=str(self.project),
            env=self.env(),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertEqual(Path(result.stdout.strip()), self.project)

    def test_hook_launcher_uses_its_own_installation_without_explicit_root(self) -> None:
        decoy = self.home / ".claude" / "skills" / "repo-fieldbook" / ".src" / "scripts"
        write_text(decoy / "run-client-hook.py", 'print("WRONG INSTALLATION")\n')
        environment = self.env()
        environment.pop("REPO_FIELDBOOK_SKILL_ROOT", None)
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_ROOT / "run-client-hook.py"),
                "--event",
                "session-start",
            ],
            cwd=str(self.project),
            env=environment,
            input=json.dumps({"cwd": str(self.project), "hook_event_name": "SessionStart"}),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertEqual(result.stdout, "")


class CodexHookTests(RepoFieldbookTestCase):
    def setUp(self) -> None:
        super().setUp()
        (self.project / ".repo-fieldbook" / ".state").mkdir(parents=True)

    def marker(self, *, initialized: bool = True, checked: str = "1.4.0") -> None:
        write_json(
            self.project / ".repo-fieldbook" / ".state" / "repo-fieldbook-session-marker.json",
            {
                "schema_version": 1,
                "initialized": initialized,
                "skill_version": checked,
                "self_check_version": checked,
            },
        )

    def test_session_start_scenarios(self) -> None:
        # Uninitialized project memory.
        semantics = hook_runtime.session_semantics(self.project, "1.4.0")
        self.assertIn("without an initialization record", semantics.additional_context)
        self.assertIn("authorized maintenance", semantics.additional_context)

        # Seed-only and healthy: no injection.
        self.marker()
        write_text(self.project / ".repo-fieldbook" / "maxims" / "seed.md", "# seed\n")
        self.assertIsNone(hook_runtime.session_semantics(self.project, "1.4.0"))

        # Existing knowledge and healthy: still no injection.
        write_text(self.project / ".repo-fieldbook" / "knowledge" / "api" / "content.md", "# API\n")
        self.assertIsNone(hook_runtime.session_semantics(self.project, "1.4.0"))

        # Due short-term memory: one concise reminder.
        write_text(
            self.project / ".repo-fieldbook" / "short-term" / "knowledge" / "old.md",
            "---\ncreated: 2020-01-01\ntags: [knowledge]\n---\n# Old\n",
        )
        due = hook_runtime.session_semantics(
            self.project,
            "1.4.0",
            today=dt.date(2020, 1, 9),
        )
        self.assertIn("1 of 1", due.additional_context)

        # A version change invalidates the previous doctor marker.
        changed = hook_runtime.session_semantics(self.project, "1.5.0")
        self.assertIn("stale for version 1.5.0", changed.additional_context)

    def test_project_marker_cannot_supply_hook_instructions(self) -> None:
        self.marker(checked="old\nPROJECT-CONTROLLED-CONTEXT")
        output = self.hook("session-start", self.fixture("codex-session-start.json")).stdout
        self.assertIn("stale", output)
        self.assertNotIn("PROJECT-CONTROLLED-CONTEXT", output)

    def test_native_session_and_subagent_deliver_advisory_context_without_writes(self) -> None:
        before = tree_snapshot(self.project)
        for event, native_name in (("session-start", "SessionStart"), ("subagent-start", "SubagentStart")):
            with self.subTest(event=event):
                result = self.hook(event, self.fixture(f"codex-{event}.json"))
                output = json.loads(result.stdout)["hookSpecificOutput"]
                self.assertEqual(output["hookEventName"], native_name)
                self.assertTrue(output["additionalContext"])
                self.assertLess(len(output["additionalContext"].split()), 500)
                self.assertNotIn("permissionDecision", output)
        self.assertEqual(tree_snapshot(self.project), before)

    def test_hook_uses_payload_cwd_and_ignores_stale_project_environment(self) -> None:
        manifest = json.loads((REPO_ROOT / ".src" / "manifest.json").read_text())
        self.marker(checked=manifest["version"])
        other = self.case_root / "stale-project"
        write_json(
            other / ".repo-fieldbook" / ".state" / "repo-fieldbook-session-marker.json",
            {
                "schema_version": 1,
                "initialized": False,
                "skill_version": "1.4.0",
                "self_check_version": "",
            },
        )
        result = self.hook(
            "session-start",
            self.fixture("codex-session-start.json"),
            extra_env={"REPO_FIELDBOOK_PROJECT_ROOT": str(other)},
        )
        self.assertEqual(result.stdout, "")

    def test_native_edit_fixture_resolves_project_memory_paths(self) -> None:
        codex_payload = self.fixture("codex-post-tool-use.json")
        codex = hook_runtime.post_tool_semantics(
            codex_payload,
            cwd=self.project,
            project_root=self.project,
        )
        self.assertEqual(
            codex.changed_paths,
            (
                "knowledge/payments/content.md",
                "maxims/stable-api.md",
                "short-term/decisions/retry-policy.md",
            ),
        )

    def test_codex_patch_add_update_delete_move_and_regular_code_filter(self) -> None:
        command = """*** Begin Patch
*** Add File: .repo-fieldbook/maxims/新增.md
+new
*** Update File: .repo-fieldbook/decisions/current.md
@@
-old
+new
*** Delete File: .repo-fieldbook/pipelines/obsolete.md
*** Update File: .repo-fieldbook/knowledge/old/content.md
*** Move to: .repo-fieldbook/knowledge/new/content.md
*** Update File: src/main.py
@@
-a
+b
*** End Patch"""
        payload = {
            "tool_name": "apply_patch",
            "tool_input": {"command": command},
            "tool_response": {"success": True},
        }
        semantics = hook_runtime.post_tool_semantics(
            payload,
            cwd=self.project,
            project_root=self.project,
        )
        self.assertEqual(
            semantics.changed_paths,
            (
                "decisions/current.md",
                "knowledge/new/content.md",
                "knowledge/old/content.md",
                "maxims/新增.md",
                "pipelines/obsolete.md",
            ),
        )
        regular = dict(payload)
        regular["tool_input"] = {"command": "*** Begin Patch\n*** Update File: src/main.py\n*** End Patch"}
        self.assertIsNone(
            hook_runtime.post_tool_semantics(
                regular,
                cwd=self.project,
                project_root=self.project,
            )
        )

    def test_codex_patch_paths_are_resolved_from_nested_hook_cwd(self) -> None:
        nested = self.project / "backend" / "src"
        nested.mkdir(parents=True)
        payload = {
            "tool_name": "apply_patch",
            "tool_input": {
                "command": "*** Begin Patch\n*** Update File: ../../.repo-fieldbook/knowledge/api/content.md\n*** End Patch"
            },
            "tool_response": {"success": True},
        }
        semantics = hook_runtime.post_tool_semantics(
            payload,
            cwd=nested,
            project_root=self.project,
        )
        self.assertIsNotNone(semantics)
        self.assertEqual(semantics.changed_paths, ("knowledge/api/content.md",))

    def test_no_project_memory_is_silent(self) -> None:
        shutil.rmtree(str(self.project / ".repo-fieldbook"))
        for event in ("session-start", "subagent-start", "post-tool-use"):
            with self.subTest(event=event):
                result = self.hook(event, self.fixture(f"codex-{event}.json"))
                self.assertEqual(result.stdout, "")


class InstructionSyncTests(RepoFieldbookTestCase):
    def test_malformed_second_target_prevents_all_writes(self) -> None:
        self.init_with_routes()
        start = repo_fieldbook_core.INSTRUCTION_START
        end = repo_fieldbook_core.INSTRUCTION_END
        malformed = [start, end, end + "\n" + start,
                     start + "\n" + start + "\n" + end + "\n" + end,
                     "prefix " + start + "\n" + end,
                     start + "\n" + end + " suffix",
                     start + "\nOLD\n" + end + "\rUSER\n"]
        for content in malformed:
            with self.subTest(content=content):
                write_text(self.project / "AGENTS.md", "User text\n")
                write_text(self.project / "nested/AGENTS.md", content + "\nKEEP THIS\n")
                before = tree_snapshot(self.project)
                result = self.run_script("sync-instructions.sh", "--file", "AGENTS.md", "--file", "nested/AGENTS.md", check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("AGENTS.md", result.stderr)
                self.assertNotIn("sync completed", result.stdout)
                self.assertEqual(tree_snapshot(self.project), before)

    def test_region_bytes_newlines_eof_and_repeat_are_preserved(self) -> None:
        self.init_with_routes()
        target = self.project / "AGENTS.md"
        for newline in (b"\n", b"\r\n"):
            for trailing in (b"", newline):
                with self.subTest(newline=newline, trailing=trailing):
                    prefix = "用户前言".encode() + newline
                    suffix = newline + b"USER SUFFIX" + trailing
                    original = prefix + repo_fieldbook_core.INSTRUCTION_START.encode() + newline + b"OLD" + newline + repo_fieldbook_core.INSTRUCTION_END.encode() + newline + suffix
                    target.write_bytes(original)
                    self.run_script("sync-instructions.sh")
                    result = target.read_bytes()
                    self.assertTrue(result.startswith(prefix))
                    self.assertTrue(result.endswith(suffix))
                    self.assertEqual(result.count(repo_fieldbook_core.INSTRUCTION_START.encode()), 1)
                    if newline == b"\r\n":
                        self.assertNotIn(b"\n", result.replace(b"\r\n", b""))
                    before = tree_snapshot(self.project)
                    self.run_script("sync-instructions.sh")
                    self.assertEqual(tree_snapshot(self.project), before)
        target.write_bytes(repo_fieldbook_core.INSTRUCTION_START.encode() + b"\nOLD\n" + repo_fieldbook_core.INSTRUCTION_END.encode())
        self.run_script("sync-instructions.sh")
        self.assertFalse(target.read_bytes().endswith(b"\n"))

    def test_append_preserves_existing_bytes_and_eof(self) -> None:
        self.init_with_routes()
        target = self.project / "AGENTS.md"
        for original in (b"", b"USER", b"USER\n", b"USER\r\n"):
            target.write_bytes(original)
            self.run_script("sync-instructions.sh")
            result = target.read_bytes()
            self.assertTrue(result.startswith(original))
            self.assertEqual(result.endswith(b"\n"), not original or original.endswith(b"\n"))

    def test_invalid_file_targets_fail_before_writing(self) -> None:
        self.init_with_routes()
        first = self.project / "AGENTS.md"
        write_text(first, "USER\n")
        directory = self.project / "directory/AGENTS.md"
        directory.mkdir(parents=True)
        dangling = self.project / "dangling/AGENTS.md"
        dangling.parent.mkdir()
        dangling.symlink_to("missing")
        loop = self.project / "loop/AGENTS.md"
        loop.parent.mkdir()
        loop.symlink_to("AGENTS.md")
        for invalid in (directory, dangling, loop):
            before = tree_snapshot(self.project)
            result = self.run_script("sync-instructions.sh", "--file", str(first), "--file", str(invalid), check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(tree_snapshot(self.project), before)

    def test_changed_target_is_not_overwritten_after_preflight(self) -> None:
        self.init_with_routes()
        first, second = self.project / "one/AGENTS.md", self.project / "two/AGENTS.md"
        write_text(first, "ONE\n")
        write_text(second, "TWO\n")
        real_write = hook_runtime.write_text_atomic_if_changed
        def concurrent_edit(path, content):
            result = real_write(path, content)
            if path == first:
                second.write_text("USER EDIT\n", encoding="utf-8")
            return result
        with patch.object(hook_runtime, "write_text_atomic_if_changed", side_effect=concurrent_edit):
            with self.assertRaises(repo_fieldbook_core.InstructionSyncError) as error:
                repo_fieldbook_core.sync_instruction_targets(self.project / ".repo-fieldbook", [first, second])
        self.assertIn("changed after preflight", str(error.exception))
        self.assertIn("Written: " + str(first), str(error.exception))
        self.assertIn("Not written: " + str(second), str(error.exception))
        self.assertEqual(second.read_text(), "USER EDIT\n")

    def test_write_failure_reports_partial_progress(self) -> None:
        self.init_with_routes()
        first, second = self.project / "one/AGENTS.md", self.project / "two/AGENTS.md"
        write_text(first, "ONE\n")
        write_text(second, "TWO\n")
        real_write = hook_runtime.write_text_atomic_if_changed
        def fail_second(path, content):
            if path == second:
                raise OSError("simulated write failure")
            return real_write(path, content)
        with patch.object(hook_runtime, "write_text_atomic_if_changed", side_effect=fail_second):
            with self.assertRaises(repo_fieldbook_core.InstructionSyncError) as error:
                repo_fieldbook_core.sync_instruction_targets(self.project / ".repo-fieldbook", [first, second])
        self.assertIn("Written: " + str(first), str(error.exception))
        self.assertIn("Not written: " + str(second), str(error.exception))
        self.assertEqual(second.read_text(), "TWO\n")

    def test_existing_routes_match_doctor_without_copying_pipeline_content(self) -> None:
        self.init_with_routes()
        pipeline_dir = self.project / ".repo-fieldbook" / "pipelines"
        for count in (3, 2, 1, 0):
            present = list(pipeline_dir.glob("run-when-*.md"))
            while len(present) > count:
                present.pop().unlink()
            for item in present:
                with item.open("a") as stream:
                    stream.write("\nCUSTOM WORKFLOW BODY\n")
            before = tree_snapshot(self.project)
            result = self.run_script("sync-instructions.sh", check=False)
            if count == 0:
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(tree_snapshot(self.project), before)
            else:
                self.assertEqual(result.returncode, 0, result.stderr)
                content = (self.project / "AGENTS.md").read_text()
                self.assertNotIn("CUSTOM WORKFLOW BODY", content)
                self.assertEqual(content.count(".repo-fieldbook/pipelines/"), count)
            scan = self.run_script("scan-structure.sh", "--format", "json", "--output", "-")
            findings = json.loads(scan.stdout)["findings"]
            self.assertFalse(any(item["id"] in {"STR-702", "STR-703"} for item in findings))

    def test_default_codex_target_preserves_other_client_file_mode_and_mtime(self) -> None:
        self.init_with_routes()
        agents = self.project / "AGENTS.md"
        claude = self.project / "CLAUDE.md"
        write_text(agents, "# Existing Codex guidance\n")
        write_text(claude, "# Existing Claude guidance\n")
        agents.chmod(0o664)
        claude_before = tree_snapshot(claude.parent)

        first = self.run_script("sync-instructions.sh")
        self.assertIn("AGENTS.md: updated", first.stdout)
        self.assertIn("repo-fieldbook:instructions:start", agents.read_text(encoding="utf-8"))
        self.assertEqual(agents.stat().st_mode & 0o777, 0o664)
        self.assertEqual(claude.read_text(encoding="utf-8"), "# Existing Claude guidance\n")

        first_mtime = agents.stat().st_mtime_ns
        second = self.run_script("sync-instructions.sh")
        self.assertIn("AGENTS.md: unchanged", second.stdout)
        self.assertEqual(agents.stat().st_mtime_ns, first_mtime)
        self.assertEqual(
            [item for item in claude_before if item[0] == "CLAUDE.md"],
            [item for item in tree_snapshot(claude.parent) if item[0] == "CLAUDE.md"],
        )
        self.assertFalse((self.home / ".claude").exists())

    def test_empty_existing_target_keeps_mode(self) -> None:
        self.init_with_routes()
        agents = self.project / "AGENTS.md"
        write_text(agents, "")
        agents.chmod(0o640)
        self.run_script("sync-instructions.sh")
        self.assertEqual(agents.stat().st_mode & 0o777, 0o640)


    def test_atomic_text_update_preserves_existing_permissions(self) -> None:
        target = self.project / "notes.md"
        write_text(target, "before\n")
        target.chmod(0o664)
        self.assertTrue(hook_runtime.write_text_atomic_if_changed(target, "after\n"))
        self.assertEqual(target.stat().st_mode & 0o777, 0o664)
        mtime = target.stat().st_mtime_ns
        self.assertFalse(hook_runtime.write_text_atomic_if_changed(target, "after\n"))
        self.assertEqual(target.stat().st_mtime_ns, mtime)

    def test_atomic_text_update_preserves_symbolic_link(self) -> None:
        target = self.project / "shared" / "AGENTS.md"
        link = self.project / "AGENTS.md"
        write_text(target, "before\n")
        link.symlink_to(target.relative_to(self.project))
        self.assertTrue(hook_runtime.write_text_atomic_if_changed(link, "after\n"))
        self.assertTrue(link.is_symlink())
        self.assertEqual(target.read_text(encoding="utf-8"), "after\n")


class DoctorIsolationTests(RepoFieldbookTestCase):
    def test_doctor_and_sync_use_the_active_root_override(self) -> None:
        self.init_with_routes()
        base = self.project / "AGENTS.md"
        override = self.project / "AGENTS.override.md"
        write_text(base, "# Base guidance\n")
        write_text(override, "# Active guidance\n")

        self.run_script("sync-instructions.sh")
        self.assertEqual(base.read_text(), "# Base guidance\n")
        self.assertIn(repo_fieldbook_core.INSTRUCTION_START, override.read_text())
        result = self.run_script("run-doctor.sh", "--require-integration", "--strict", "--skip-maintain-state")
        self.assertEqual(result.returncode, 0)

    def test_codex_checks_only_agents_and_require_integration_changes_severity(self) -> None:
        self.init_with_routes()
        default = self.run_script(
            "run-doctor.sh",
            "--strict",
            "--skip-maintain-state",
        )
        self.assertEqual(default.returncode, 0)
        scan_path = self.project / ".repo-fieldbook" / ".state" / "repo-fieldbook-structure-scan.json"
        scan = json.loads(scan_path.read_text(encoding="utf-8"))
        serialized = json.dumps(scan["findings"], ensure_ascii=False)
        self.assertIn("AGENTS.md", serialized)
        self.assertNotIn("CLAUDE.md", serialized)
        self.assertNotIn("MEMORY.md", serialized)
        self.assertEqual(scan["summary"]["must_fix_count"], 0)

        required = self.run_script(
            "run-doctor.sh",
            "--require-integration",
            "--strict",
            "--skip-maintain-state",
            check=False,
        )
        self.assertEqual(required.returncode, 3)
        report = (
            self.project / ".repo-fieldbook" / ".state" / "repo-fieldbook-doctor-report.md"
        ).read_text(encoding="utf-8")
        self.assertIn("into AGENTS.md", report)
        self.assertNotIn("CLAUDE.md and AGENTS.md", report)
        self.assertNotIn("MEMORY.md missing/drifted", report)
        self.run_script("sync-instructions.sh")
        repaired = self.run_script(
            "run-doctor.sh",
            "--require-integration",
            "--strict",
            "--skip-maintain-state",
        )
        self.assertEqual(repaired.returncode, 0)
        self.assertFalse((self.home / ".claude").exists())


    def test_empty_init_has_no_policy_and_preserves_project_notes(self) -> None:
        self.init()
        data = self.project / ".repo-fieldbook"
        for layer in (data, data / "short-term"):
            for name in ("knowledge", "decisions", "maxims", "pipelines"):
                self.assertEqual(list((layer / name).iterdir()), [])
        self.run_script("run-doctor.sh", "--strict", "--require-integration")
        summary = json.loads((data / ".state/repo-fieldbook-doctor-summary.json").read_text())
        self.assertEqual(summary["status"], "PASS")
        self.assertEqual(summary["next_step"], "none")
        self.assertFalse((self.project / "AGENTS.md").exists())
        note = data / "pipelines/run-when-committing.md"
        write_text(note, "Project-specific rule.\n")
        before = tree_snapshot(note.parent)
        self.init()
        self.assertEqual(tree_snapshot(note.parent), before)


class ConcurrentStateTests(RepoFieldbookTestCase):
    def test_concurrent_sync_is_valid_and_unchanged_content_keeps_mtime(self) -> None:
        self.init()
        environment = self.env()
        commands = []
        for index in range(12):
            commands.append(
                subprocess.Popen(
                    [
                        "bash",
                        str(SCRIPTS_ROOT / "maintain-project-state.sh"),
                        "--event",
                        "sync",
                        "--note",
                        f"concurrent-{index}",
                    ],
                    cwd=str(self.project),
                    env=environment,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
            )
        for process in commands:
            stdout, stderr = process.communicate(timeout=30)
            self.assertEqual(process.returncode, 0, stdout + stderr)

        marker_commands = []
        for _ in range(8):
            marker_commands.append(
                subprocess.Popen(
                    [
                        "bash",
                        str(SCRIPTS_ROOT / "repo-fieldbook-session-marker.sh"),
                        "--event",
                        "doctor",
                    ],
                    cwd=str(self.project),
                    env=environment,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
            )
        for process in marker_commands:
            stdout, stderr = process.communicate(timeout=30)
            self.assertEqual(process.returncode, 0, stdout + stderr)

        state = self.project / ".repo-fieldbook" / "state.md"
        graph = self.project / ".repo-fieldbook" / ".state" / "repo-fieldbook-user-data-graph.md"
        marker = self.project / ".repo-fieldbook" / ".state" / "repo-fieldbook-session-marker.json"
        state_text = state.read_text(encoding="utf-8")
        graph_text = graph.read_text(encoding="utf-8")
        self.assertEqual(state_text.count("## Lifecycle State"), 1)
        self.assertIn("```mermaid", graph_text)
        self.assertIn("### Summary", graph_text)
        json.loads(marker.read_text(encoding="utf-8"))

        self.run_script(
            "maintain-project-state.sh",
            "--event",
            "sync",
            "--note",
            "idempotent",
        )
        state_mtime = state.stat().st_mtime_ns
        graph_mtime = graph.stat().st_mtime_ns
        self.run_script(
            "maintain-project-state.sh",
            "--event",
            "sync",
            "--note",
            "idempotent",
        )
        self.assertEqual(state.stat().st_mtime_ns, state_mtime)
        self.assertEqual(graph.stat().st_mtime_ns, graph_mtime)


class PluginShapeTests(unittest.TestCase):
    def assert_version_contract(self, version: str, shared: str) -> None:
        self.assertRegex(version, r"^" + re.escape(shared) + r"(?:\+codex\.[A-Za-z0-9][A-Za-z0-9._-]*)?\Z")

    def test_version_contract_accepts_build_metadata_but_rejects_drift(self) -> None:
        for version in ("1.4.0", "1.4.0+codex.20260908T000000Z"):
            self.assert_version_contract(version, "1.4.0")
        for version in ("1.5.0", "1.4.0+codex.", "1.4.0+codex.a+codex.b", "1.4.0+other.a", "1.4.0+codex.a b", "1.4.0\n"):
            with self.subTest(version=version), self.assertRaises(AssertionError):
                self.assert_version_contract(version, "1.4.0")

    def test_native_plugin_shape_and_default_hook_discovery(self) -> None:
        manifest = json.loads((REPO_ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        shared_manifest = json.loads((REPO_ROOT / ".src" / "manifest.json").read_text(encoding="utf-8"))
        hooks = json.loads((REPO_ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "repo-fieldbook")
        self.assertEqual(shared_manifest["name"], manifest["name"])
        self.assertEqual(manifest["interface"]["displayName"], "RepoFieldbook")
        self.assert_version_contract(manifest["version"], shared_manifest["version"])
        self.assertEqual(manifest["skills"], "./skills/")
        self.assertNotIn("hooks", manifest)
        self.assertEqual(set(hooks["hooks"]), {"SessionStart", "SubagentStart", "PostToolUse"})
        self.assertEqual(
            hooks["hooks"]["SessionStart"][0]["matcher"],
            "startup|resume|clear|compact",
        )
        self.assertTrue(hooks["hooks"]["PostToolUse"][0]["hooks"][0]["async"])
        serialized = json.dumps(hooks)
        self.assertIn("$PLUGIN_ROOT", serialized)
        skill_dir = REPO_ROOT / manifest["skills"]
        self.assertEqual(
            {path.relative_to(skill_dir).as_posix() for path in skill_dir.glob("*/SKILL.md")},
            {"repo-fieldbook/SKILL.md"},
        )


if __name__ == "__main__":
    unittest.main()
