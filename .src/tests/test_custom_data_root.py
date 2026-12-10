from __future__ import annotations

import json

from support import RepoFieldbookTestCase, tree_snapshot, write_text


class CustomDataRootTests(RepoFieldbookTestCase):
    def test_relative_root_keeps_migration_and_doctor_in_the_selected_directory(self) -> None:
        work_dir = self.project / "nested"
        work_dir.mkdir()
        data_root = work_dir / "project notes"
        state_dir = data_root / ".state"
        default_root = self.project / ".repo-fieldbook"
        write_text(default_root / "knowledge/local/content.md", "# Existing notes\n")
        default_snapshot = tree_snapshot(default_root)
        options = ("--root", data_root.name, "--client", "codex")
        environment = {
            "REPO_FIELDBOOK_PROJECT_ROOT": "..",
            "REPO_FIELDBOOK_DATA_ROOT": "unused notes",
        }

        self.run_script("run-migrate.sh", *options, project=work_dir, extra_env=environment)

        for name in (
            "repo-fieldbook-migrate-report.md",
            "repo-fieldbook-migrate-summary.json",
            "repo-fieldbook-migration-actions.json",
            "repo-fieldbook-user-data-graph.md",
        ):
            self.assertTrue((state_dir / name).is_file(), name)
        marker_path = state_dir / "repo-fieldbook-session-marker.json"
        self.assertEqual(json.loads(marker_path.read_text())["last_event"], "migrate")

        self.run_script("run-doctor.sh", *options, "--strict", project=work_dir, extra_env=environment)

        self.assertTrue((state_dir / "repo-fieldbook-doctor-report.md").is_file())
        self.assertTrue((state_dir / "repo-fieldbook-doctor-summary.json").is_file())
        marker = json.loads(marker_path.read_text())
        self.assertEqual(marker["last_event"], "doctor")
        self.assertEqual(marker["project_root"], str(self.project))
        self.assertEqual(marker["self_check_version"], marker["skill_version"])
        state = (data_root / "state.md").read_text()
        self.assertIn("- Last Event: doctor", state)
        self.assertIn("- User Data: `nested/project notes/`", state)
        self.assertIn("`nested/project notes/.state/repo-fieldbook-user-data-graph.md`", state)
        self.assertEqual(tree_snapshot(default_root), default_snapshot)
        self.assertFalse((work_dir / "unused notes").exists())
        self.assertFalse((self.home / ".claude").exists())

    def test_explicit_state_directory_overrides_the_environment_for_every_output(self) -> None:
        data_root = self.project / "notes"
        state_dir = self.project / "runtime files"
        environment = {
            "REPO_FIELDBOOK_DATA_ROOT": data_root.name,
            "REPO_FIELDBOOK_STATE_ROOT": "unused runtime",
        }
        options = ("--state-dir", state_dir.name, "--client", "generic")
        ignore_path = state_dir / ".gitignore"
        ignore_contents = "# Existing runtime rules\n*\n!keep.md\n"
        write_text(ignore_path, ignore_contents)

        self.run_script("run-migrate.sh", *options, extra_env=environment)
        self.run_script("run-doctor.sh", *options, "--strict", extra_env=environment)

        self.assertTrue((state_dir / "repo-fieldbook-migrate-summary.json").is_file())
        self.assertTrue((state_dir / "repo-fieldbook-doctor-summary.json").is_file())
        self.assertTrue((state_dir / "repo-fieldbook-user-data-graph.md").is_file())
        self.assertEqual(ignore_path.read_text(), ignore_contents)
        marker = json.loads((state_dir / "repo-fieldbook-session-marker.json").read_text())
        self.assertEqual(marker["last_event"], "doctor")
        state = (data_root / "state.md").read_text()
        self.assertIn("- Runtime State: `runtime files/`", state)
        self.assertIn("`runtime files/repo-fieldbook-user-data-graph.md`", state)
        self.assertFalse((data_root / ".state").exists())
        self.assertFalse((self.project / ".repo-fieldbook").exists())
        self.assertFalse((self.project / "unused runtime").exists())

        write_text(data_root / "short-term/knowledge/example/content.md", "---\ncreated: 2020-01-01\n---\n# Example\n")
        session = self.run_script(
            "repo-fieldbook-session-marker.sh",
            "--mode", "session-start",
            "--client", "codex",
            extra_env={**environment, "REPO_FIELDBOOK_STATE_ROOT": state_dir.name},
        )
        output = json.loads(session.stdout)
        self.assertIn("1 short-term item(s) have reached review age", output["systemMessage"])
