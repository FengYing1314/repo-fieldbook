from __future__ import annotations

import json
import subprocess
import sys

from support import REPO_ROOT, SCRIPTS_ROOT, RepoFieldbookTestCase, tree_snapshot, write_text


class DeepSeekHarnessTests(RepoFieldbookTestCase):
    def invoke(self, event, **overrides):
        payload = {"cwd": str(self.project), "workspacePaths": [str(self.project)], **overrides}
        result = subprocess.run(
            [sys.executable, "-I", str(SCRIPTS_ROOT / "run-client-hook.py"), "--dsh", "--event", event],
            input=json.dumps(payload), cwd=self.home, env=self.env(self.home),
            text=True, capture_output=True, check=True,
        )
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def test_bundle_uses_the_shared_skill_and_runtime(self):
        package = json.loads((REPO_ROOT / "package.json").read_text())
        shared = json.loads((REPO_ROOT / ".src/manifest.json").read_text())
        self.assertEqual(package["version"], shared["version"])
        self.assertTrue((REPO_ROOT / package["main"]).is_file())
        patch = REPO_ROOT / package["dsh"]["bundle"]["patch"]
        self.assertIn("name: " + package["name"], patch.read_text())
        self.assertIn(f"skills/{shared['name']}/SKILL.md", package["files"])

    def test_local_session_and_subagent_notices_do_not_modify_notes(self):
        self.assertEqual(self.invoke("session-start"), {})
        self.init()
        before = tree_snapshot(self.project)
        self.assertIn("Health check", self.invoke("session-start")["context"])
        self.assertIn("read-only recall", self.invoke("subagent-start")["context"])
        self.assertEqual(self.invoke("session-start", workspacePaths=[]), {})
        self.assertEqual(self.invoke("subagent-start", cwd=""), {})
        self.assertEqual(tree_snapshot(self.project), before)

    def test_batch_ignores_irrelevant_edits_without_losing_the_first_valid_note(self):
        self.init()
        data = self.project / ".repo-fieldbook"
        note = data / "knowledge/issue/content.md"
        write_text(note, "Example\n")
        ignored = [
            {"tool": "read", "path": str(note)},
            {"tool": "edit", "path": str(data / "state.md")},
            {"tool": "write", "path": str(self.home / ".repo-fieldbook/decisions/x.md")},
        ]
        before = tree_snapshot(self.project)
        self.assertEqual(self.invoke("post-tool-use", edits=ignored), {})
        self.assertEqual(tree_snapshot(self.project), before)
        self.assertEqual(self.invoke("post-tool-use", edits=[{"tool": "edit", "path": str(note)}, *ignored]), {})
        self.assertIn("posttooluse edit: knowledge/issue/content.md", (data / "state.md").read_text())
        self.assertEqual(note.read_text(), "Example\n")

    def test_dsh_doctor_sync_and_marker_stay_separate_from_other_hosts(self):
        self.init_with_routes()
        state = self.project / ".repo-fieldbook/.state"
        for name in ("AGENTS.override.md", "CLAUDE.md", "AGENTS.local.md"):
            write_text(self.project / name, "Preserve\n")
        args = ("--strict", "--require-integration", "--dsh")
        self.assertEqual(self.run_script("run-doctor.sh", *args, check=False).returncode, 3)
        self.assertIn("sync-instructions --dsh", (state / "repo-fieldbook-dsh-doctor-report.md").read_text())
        self.run_script("sync-instructions.sh", "--dsh")
        self.run_script("run-doctor.sh", *args)
        self.assertEqual(self.invoke("session-start"), {})
        self.assertIn("run-when-reviewing-code.md", (self.project / "AGENTS.md").read_text())
        for name in ("AGENTS.override.md", "CLAUDE.md", "AGENTS.local.md"):
            self.assertEqual((self.project / name).read_text(), "Preserve\n")
        self.assertFalse((state / "repo-fieldbook-doctor-summary.json").exists())
        self.assertIn("Health check", self.hook("session-start", {"cwd": str(self.project)}).stdout)
        self.run_script("run-doctor.sh", "--antigravity", "--strict")
        marker = state / "repo-fieldbook-session-marker.json"
        # 模拟同一项目中旧版客户端重写初始化文件。
        write_text(marker, '{"schema_version":1,"initialized":true,"self_check_version":"3.1.0"}')
        self.assertEqual(self.invoke("session-start"), {})
        summary = state / "repo-fieldbook-dsh-doctor-summary.json"
        summary.unlink()
        summary.symlink_to(state / "repo-fieldbook-antigravity-doctor-summary.json")
        self.assertIn("incomplete", self.invoke("session-start")["context"])
        before = tree_snapshot(self.project)
        for script in ("sync-instructions.sh", "run-doctor.sh", "scan-structure.sh"):
            self.assertNotEqual(self.run_script(script, "--antigravity", "--dsh", check=False).returncode, 0)
        self.assertEqual(tree_snapshot(self.project), before)
