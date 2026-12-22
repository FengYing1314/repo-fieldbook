from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import unittest
from concurrent.futures import ThreadPoolExecutor

from support import REPO_ROOT, RepoFieldbookTestCase, tree_snapshot, write_text


class AntigravityTests(RepoFieldbookTestCase):
    def setUp(self):
        super().setUp()
        self.data = self.project / ".repo-fieldbook"
        self.note = self.data / "knowledge/发现/content.md"
        self.hooks = json.loads((REPO_ROOT / "hooks.json").read_text())["repo-fieldbook"]

    def invoke(self, event, **changes):
        payload = {
            "hookEventName": event, "cwd": str(self.project), "workspacePaths": [str(self.project)],
            "conversationId": "main", "rootConversationId": "main",
            **changes,
        }
        handler = self.hooks[event][0]
        if event == "PostToolUse":
            handler = handler["hooks"][0]
        result = subprocess.run(
            ["sh", "-c", handler["command"]], cwd=REPO_ROOT, env=self.env(self.home),
            input=json.dumps(payload), text=True, capture_output=True, check=True,
        )
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def test_plugin_discovery_and_event_contract(self):
        plugin = json.loads((REPO_ROOT / ".antigravity-plugin/plugin.json").read_text())
        shared = json.loads((REPO_ROOT / ".src/manifest.json").read_text())
        self.assertEqual(plugin["version"], shared["version"])
        self.assertEqual(plugin["name"], shared["name"])
        self.assertTrue((REPO_ROOT / "skills" / plugin["name"] / "SKILL.md").is_file())
        self.assertEqual(set(self.hooks), {"SessionStart", "PostToolUse"})
        matcher = self.hooks["PostToolUse"][0]["matcher"]
        for name in ("edit_file", "write_file"):
            self.assertRegex(name, matcher)
        for name in ("read_file", "run_command", "other_edit_file"):
            self.assertIsNone(re.search(matcher, name))

    def test_session_start_is_read_only_and_uses_native_context(self):
        self.assertEqual(self.invoke("SessionStart"), {})
        self.init()
        before = tree_snapshot(self.project)
        for conversation, expected in (("main", "Health check"), ("child", "read-only recall")):
            response = self.invoke("SessionStart", conversationId=conversation)
            message = response["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn(expected, message)
            self.assertEqual(response, {"injectSteps": [{"systemMessage": {"systemMessage": message}}]})
        self.assertEqual(tree_snapshot(self.project), before)
        self.run_script("run-doctor.sh", "--antigravity", "--strict")
        self.assertEqual(self.invoke("SessionStart"), {})

    def test_session_never_inherits_outside_the_active_workspace_or_repository(self):
        self.data.mkdir()
        nested = self.project / "child"
        nested.mkdir()
        self.assertTrue(self.invoke("SessionStart", cwd=str(nested)))
        for change in (
            {"cwd": ""}, {"cwd": "."}, {"workspacePaths": []}, {"workspacePaths": [str(self.home)]},
            {"cwd": str(nested), "workspacePaths": [str(nested), str(self.project)]},
            {"hookEventName": "PostToolUse"},
        ):
            with self.subTest(change=change):
                self.assertEqual(self.invoke("SessionStart", **change), {})
        (nested / ".git").mkdir()
        self.assertEqual(self.invoke("SessionStart", cwd=str(nested)), {})

    def test_health_checks_are_scoped_to_the_client(self):
        self.init_with_routes()
        override = self.project / "AGENTS.override.md"
        write_text(override, "Codex only\n")
        self.run_script("sync-instructions.sh", "--antigravity")
        self.run_script("run-doctor.sh", "--antigravity", "--strict", "--require-integration")
        self.assertEqual(self.invoke("SessionStart"), {})
        codex = {"cwd": str(self.project)}
        self.assertIn("Health check", self.hook("session-start", codex).stdout)
        self.run_script("sync-instructions.sh")
        self.run_script("run-doctor.sh", "--strict", "--require-integration")
        self.assertEqual(self.hook("session-start", codex).stdout, "")
        self.assertEqual(self.invoke("SessionStart"), {})
        codex_report = self.data / ".state/repo-fieldbook-doctor-report.md"
        before = codex_report.read_bytes()
        (self.project / "AGENTS.md").unlink()
        failed = self.run_script("run-doctor.sh", "--antigravity", "--strict", "--require-integration", check=False)
        self.assertEqual(failed.returncode, 3)
        self.assertTrue(self.invoke("SessionStart"))
        self.assertEqual(self.hook("session-start", codex).stdout, "")
        self.assertEqual(codex_report.read_bytes(), before)

    def test_successful_edit_refreshes_only_derived_state_in_the_bound_project(self):
        (self.data / ".state").mkdir(parents=True)
        write_text(self.note, "# Example\n")
        for tool, path in (("write_file", self.note), ("edit_file", self.note.relative_to(self.project))):
            with self.subTest(tool=tool):
                call = {"name": tool, "args": {"Path": str(path)}}
                self.assertEqual(self.invoke("PostToolUse", toolCall=call), {})
                self.assertIn(tool, (self.data / "state.md").read_text())
                self.assertTrue((self.data / ".state/repo-fieldbook-user-data-graph.md").is_file())
                self.assertEqual(self.note.read_text(), "# Example\n")
                self.assertFalse((self.home / ".repo-fieldbook").exists())

    def test_overlapping_checks_keep_their_own_integration_requirements(self):
        self.init_with_routes()
        with ThreadPoolExecutor(max_workers=3) as pool:
            checks = [
                pool.submit(self.run_script, "run-doctor.sh", "--strict", *args, check=False)
                for args in (("--antigravity", "--require-integration"), ("--antigravity",), ())
            ]
            for job, client, status, code in zip(
                checks, ("antigravity", "antigravity", "codex"), ("FAIL", "PASS_WITH_WARNINGS", "PASS_WITH_WARNINGS"),
                (3, 0, 0),
            ):
                result = job.result(timeout=40)
                self.assertEqual(result.returncode, code, result.stderr)
                summary = json.loads(result.stdout.splitlines()[0])
                self.assertEqual((summary["client"], summary["status"]), (client, status))

    def test_doctor_keeps_its_graph_when_another_refresh_replaces_the_file(self):
        self.init_with_routes()
        self.run_script("sync-instructions.sh", "--antigravity")
        workflow = self.data / "pipelines/run-when-reviewing-code.md"
        write_text(workflow, workflow.read_text() + "\n[[knowledge/中文缺失/content]]\n")
        plugin = self.case_root / "plugin"
        shutil.copytree(REPO_ROOT / ".src", plugin / ".src")
        shutil.copytree(REPO_ROOT / "skills", plugin / "skills")
        scripts = plugin / ".src/scripts"
        generator = scripts / "generate-user-data-graph.sh"
        # 模拟另一轮刷新在生成图谱之后、合并报告之前发布没有断链的图。
        generator.rename(scripts / "original.sh")
        write_text(generator, '''#!/bin/bash
set -eu
bash "$(dirname "$0")/original.sh" "$@"
printf '%s\\n' '- Notes scanned: 0' '- Links found: 0' '- Links resolved: 0' '- Links unresolved: 0' > "$REPO_FIELDBOOK_STATE_ROOT/repo-fieldbook-user-data-graph.md"
''')
        generator.chmod(0o755)
        for flags in ([], ["--skip-maintain-state"]):
            result = self.run_script(str(scripts / "run-doctor.sh"), "--strict", "--antigravity",
                                     *flags, check=False, extra_env={"REPO_FIELDBOOK_SKILL_ROOT": str(plugin),
                                                                    "PYTHONIOENCODING": "gbk:backslashreplace"})
            self.assertEqual(result.returncode, 3, result.stderr)
            report = self.data / ".state/repo-fieldbook-antigravity-doctor-report.md"
            self.assertIn("Unresolved link [[knowledge/中文缺失/content]]", report.read_text())

    @unittest.skipIf(os.name != "posix" or os.geteuid() == 0, "需要普通用户的文件权限语义")
    def test_unreadable_long_term_note_invalidates_only_this_clients_health_check(self):
        self.init()
        self.run_script("run-doctor.sh", "--strict")
        self.run_script("run-doctor.sh", "--antigravity", "--strict")
        write_text(self.note, "unreadable\n")
        self.note.chmod(0)
        result = self.run_script("run-doctor.sh", "--antigravity", "--strict", check=False)
        self.assertNotEqual(result.returncode, 0)
        summary = self.data / ".state/repo-fieldbook-antigravity-doctor-summary.json"
        self.assertEqual(json.loads(summary.read_text())["status"], "ERROR")
        self.assertIn("incomplete", str(self.invoke("SessionStart")))
        self.assertEqual(self.hook("session-start", {"cwd": str(self.project)}).stdout, "")

    def test_failed_unrelated_redirected_and_cross_project_edits_are_ignored(self):
        (self.data / ".state").mkdir(parents=True)
        write_text(self.note, "# Example\n")
        external = self.home / ".repo-fieldbook/knowledge/other/content.md"
        write_text(external, "# Other project\n")
        alias = self.note.with_name("alias.md")
        alias.symlink_to(self.note)
        attachment = self.note.parent / "source/example.md"
        write_text(attachment, "Attachment\n")
        stray = self.data / "short-term/other.md"
        write_text(stray, "Unclassified\n")
        before = tree_snapshot(self.case_root)
        call = {"name": "edit_file", "args": {"Path": str(self.note)}}
        for change in (
            {"toolCall": call, "error": "write failed"}, {"toolCall": call, "cwd": ""},
            {"toolCall": call, "workspacePaths": [str(self.home)]},
            {"toolCall": {"name": "read_file", "args": call["args"]}},
            {"toolCall": {"name": "write_file", "args": {}}},
            *({"toolCall": {"name": "edit_file", "args": {"Path": str(path)}}}
              for path in (alias, external, attachment, stray, self.project / "main.py", self.data / "state.md")),
        ):
            with self.subTest(change=change):
                self.assertEqual(self.invoke("PostToolUse", **change), {})
                self.assertEqual(tree_snapshot(self.case_root), before)

    def test_sync_and_doctor_ignore_codex_override_and_leave_gemini_intact(self):
        self.init_with_routes()
        override = self.project / "AGENTS.override.md"
        gemini = self.project / "GEMINI.md"
        write_text(gemini, "Local rules\n")
        write_text(override, "Codex only\n")
        self.run_script("sync-instructions.sh")
        initial = override.read_bytes()
        doctor = ("run-doctor.sh", "--antigravity", "--strict", "--require-integration")
        self.assertEqual(self.run_script(*doctor, check=False).returncode, 3)
        state = self.data / ".state"
        scan = json.loads((state / "repo-fieldbook-antigravity-structure-scan.json").read_text())
        missing = next(f for f in scan["findings"] if f["id"] == "STR-701")
        self.assertIn("sync-instructions --antigravity", missing["recommended_action"])
        report = (state / "repo-fieldbook-antigravity-doctor-report.md").read_text()
        self.assertNotIn("sync-instructions to", report)
        self.assertIn("doctor --antigravity", report)
        self.run_script("sync-instructions.sh", "--antigravity")
        self.run_script(*doctor)
        self.assertEqual(override.read_bytes(), initial)
        self.assertEqual(gemini.read_text(), "Local rules\n")
        self.assertIn("run-when-reviewing-code.md", (self.project / "AGENTS.md").read_text())
        for name in ("structure-scan", "doctor-summary"):
            data = json.loads((state / f"repo-fieldbook-antigravity-{name}.json").read_text())
            self.assertEqual(data["client"], "antigravity")
        self.assertIn("`antigravity`", (state / "repo-fieldbook-antigravity-doctor-report.md").read_text())

    def test_antigravity_rejects_codex_override_even_through_a_link(self):
        self.init_with_routes()
        override = self.project / "AGENTS.override.md"
        write_text(override, "Codex only\n")
        (self.project / "AGENTS.md").symlink_to(override)
        before = tree_snapshot(self.project)
        for args in ((), ("--file", override.name)):
            result = self.run_script("sync-instructions.sh", "--antigravity", *args, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(tree_snapshot(self.project), before)
        scan = self.run_script("scan-structure.sh", "--antigravity", "--require-integration")
        self.assertTrue(json.loads(scan.stdout)["flags"]["has_unsafe_instruction_path"])
