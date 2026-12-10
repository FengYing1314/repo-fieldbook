from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from support import CORE_ROOT, REPO_ROOT, SCRIPTS_ROOT, RepoFieldbookTestCase, tree_snapshot, write_json


class ClaudeHookInstallTests(RepoFieldbookTestCase):
    def test_installer_preserves_other_hooks_in_mixed_matcher_groups(self) -> None:
        settings = self.home / ".claude/settings.json"
        command = {"type": "command", "command": "printf 'repo-fieldbook run-client-hook.py'"}
        prompt = {"type": "prompt", "prompt": "Review the pending tool action."}
        agent = {"type": "agent", "prompt": "Check the file change."}
        http = {"type": "http", "url": "https://example.test/tool-change"}
        lookalike = {
            "type": "command",
            "command": 'bash "/other/repo-fieldbook/assets/run-hook.sh" run-client-hook.py --client claude --event post-tool-use',
        }
        managed = {
            "type": "command",
            "command": f'bash "{SCRIPTS_ROOT}/run-hook.sh" run-client-hook.py --client claude --event post-tool-use',
        }
        empty_group = {"matcher": "Agent", "hooks": []}
        pre_tool_groups = [empty_group, {"matcher": "Agent", "hooks": [command, prompt]}]
        write_group = {"matcher": "Write", "hooks": [agent, managed, lookalike, http]}
        stop_groups = [{"hooks": [command]}]
        write_json(
            settings,
            {
                "hooks": {
                    "PreToolUse": pre_tool_groups,
                    "PostToolUse": [write_group],
                    "Stop": stop_groups,
                }
            },
        )

        self.run_script("install-hooks.sh")

        installed = json.loads(settings.read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(installed["PreToolUse"], pre_tool_groups)
        self.assertEqual(installed["PostToolUse"][0], {"matcher": "Write", "hooks": [agent, lookalike, http]})
        self.assertEqual(installed["PostToolUse"][1]["matcher"], "Write|Edit|MultiEdit")
        self.assertEqual(installed["PostToolUse"][1]["hooks"][0]["command"], managed["command"])
        self.assertEqual(installed["Stop"], stop_groups)

        snapshot = tree_snapshot(self.home)
        self.assertIn("already up to date", self.run_script("install-hooks.sh").stdout)
        self.assertEqual(tree_snapshot(self.home), snapshot)

    def test_reinstall_from_checkout_with_different_name_does_not_duplicate_hooks(self) -> None:
        with tempfile.TemporaryDirectory(prefix="claude-hooks-") as directory:
            checkout = Path(directory) / "custom skills" / ".src"
            scripts = checkout / "scripts"
            core = checkout / "core"
            scripts.mkdir(parents=True)
            shutil.copy2(REPO_ROOT / ".src/manifest.json", checkout)
            shutil.copytree(CORE_ROOT, core, ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copy2(SCRIPTS_ROOT / "install-hooks.sh", scripts)
            shutil.copy2(SCRIPTS_ROOT / "lib.sh", scripts)
            shutil.copy2(SCRIPTS_ROOT / "run-hook.sh", scripts)
            command = ["bash", str(scripts / "install-hooks.sh")]

            subprocess.run(command, cwd=self.project, env=self.env(), capture_output=True, check=True)
            snapshot = tree_snapshot(self.home)
            reinstall = subprocess.run(
                command,
                cwd=self.project,
                env=self.env(),
                capture_output=True,
                text=True,
                check=True,
            )

            self.assertIn("already up to date", reinstall.stdout)
            self.assertEqual(tree_snapshot(self.home), snapshot)
