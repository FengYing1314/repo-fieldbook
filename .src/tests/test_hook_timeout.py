from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import time
from unittest.mock import patch

from support import RepoFieldbookTestCase, SCRIPTS_ROOT, write_text


HOOK_SPEC = importlib.util.spec_from_file_location("repo_fieldbook_timeout_hook", SCRIPTS_ROOT / "run-client-hook.py")
hook_runner = importlib.util.module_from_spec(HOOK_SPEC)
HOOK_SPEC.loader.exec_module(hook_runner)


class HookTimeoutTests(RepoFieldbookTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.state = self.project / ".repo-fieldbook" / ".state"
        self.state.mkdir(parents=True)

    def test_timeout_stops_children_and_releases_the_maintenance_lock(self) -> None:
        fixture_plugin = self.case_root / "fixture-plugin"
        source = fixture_plugin / ".src"
        shutil.copytree(SCRIPTS_ROOT, source / "scripts")
        shutil.copytree(SCRIPTS_ROOT.parent / "core", source / "core")
        shutil.copy2(SCRIPTS_ROOT.parent / "manifest.json", source)
        graph_script = source / "scripts/generate-user-data-graph.sh"
        write_text(
            graph_script,
            "#!/bin/bash\n"
            "bash -c 'printf started > \"$REPO_FIELDBOOK_STATE_ROOT/started\"; "
            "sleep 0.5; printf late > \"$REPO_FIELDBOOK_STATE_ROOT/late-output\"'\n",
        )
        fixture_bin = self.case_root / "bin"
        flock = fixture_bin / "flock"
        write_text(flock, "#!/bin/bash\nexit 99\n")
        flock.chmod(0o755)
        environment = self.env()
        environment["PATH"] = str(fixture_bin) + os.pathsep + environment["PATH"]
        original_popen = subprocess.Popen
        requested_timeouts = []

        def accelerated_popen(*args, **kwargs):
            process = original_popen(*args, **kwargs)
            original_wait = process.wait

            def wait(timeout=None):
                if timeout == 25:
                    requested_timeouts.append(timeout)
                    deadline = time.monotonic() + 2
                    while not (self.state / "started").exists() and time.monotonic() < deadline:
                        time.sleep(0.01)
                    timeout = 0.05
                return original_wait(timeout=timeout)

            process.wait = wait
            return process

        with patch.dict(os.environ, environment), patch.object(hook_runner, "SKILL_ROOT", fixture_plugin):
            with patch.object(hook_runner.subprocess, "Popen", side_effect=accelerated_popen):
                first = hook_runner.maintain_project("codex", self.project, ("knowledge/example/content.md",), "Write")
            shutil.copy2(SCRIPTS_ROOT / graph_script.name, graph_script)
            recovered = hook_runner.maintain_project("codex", self.project, ("knowledge/example/content.md",), "Write")

        self.assertFalse(first)
        self.assertEqual(requested_timeouts, [25])
        self.assertTrue((self.state / "started").is_file())
        self.assertFalse((self.state / "late-output").exists())
        time.sleep(0.7)
        self.assertFalse((self.state / "late-output").exists())
        self.assertTrue(recovered)
        self.assertFalse((self.state / ".maintain.lock.d").exists())
        self.assertTrue((self.project / ".repo-fieldbook/state.md").is_file())

    def test_successful_real_refresh_still_creates_project_derived_state(self) -> None:
        write_text(self.project / ".repo-fieldbook/knowledge/example/content.md", "# Fixture fact\n")
        with patch.dict(os.environ, self.env()):
            result = hook_runner.maintain_project("codex", self.project, ("knowledge/example/content.md",), "Write")
        self.assertTrue(result)
        self.assertTrue((self.project / ".repo-fieldbook/state.md").is_file())
        self.assertTrue((self.state / "repo-fieldbook-user-data-graph.md").is_file())
        self.assertFalse((self.home / ".claude").exists())
        self.assertFalse((self.project / ".repo-fieldbook/decisions").exists())

    def test_maintenance_nonzero_exit_returns_failure(self) -> None:
        fixture_plugin = self.case_root / "fixture-plugin"
        write_text(fixture_plugin / ".src/scripts/maintain-project-state.sh", "#!/bin/bash\nexit 7\n")
        with patch.object(hook_runner, "SKILL_ROOT", fixture_plugin):
            self.assertFalse(hook_runner.maintain_project("codex", self.project, (), "Write"))

    def test_maintenance_launch_failure_returns_failure(self) -> None:
        with patch.object(hook_runner.subprocess, "Popen", side_effect=OSError("cannot launch fixture")):
            self.assertFalse(hook_runner.maintain_project("codex", self.project, (), "Write"))
