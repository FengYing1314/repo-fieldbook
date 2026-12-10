from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from unittest.mock import patch

from support import REPO_ROOT, RepoFieldbookTestCase, tree_snapshot, write_text

import migrate_engine


class MigrationRegressionTests(RepoFieldbookTestCase):
    def migration_actions(self) -> dict:
        actions = self.project / ".repo-fieldbook" / ".state" / "repo-fieldbook-migration-actions.json"
        return json.loads(actions.read_text(encoding="utf-8"))

    def test_preview_models_pending_state_copies_and_seed_availability(self) -> None:
        data = self.project / ".repo-fieldbook"
        state_source = self.project / ".state" / "archive" / "notes.txt"
        custom_seed = data / "pipelines" / "run-when-committing.md"
        write_text(state_source, "Runtime notes.\n")
        write_text(custom_seed, "Custom workflow.\n")

        before = tree_snapshot(self.case_root)
        result = self.run_script("run-migrate.sh", "--client", "codex", "--dry-run")
        preview, _ = json.JSONDecoder().raw_decode(result.stdout)
        self.assertEqual(tree_snapshot(self.case_root), before)
        self.assertEqual(len(preview["actions"]["migrated_files"]), 1)
        self.assertNotIn(
            str(custom_seed), preview["actions"]["created_seed_files"],
        )
        self.assertIn(str(data / ".gitignore"), preview["actions"]["created_seed_files"])

        self.run_script("run-migrate.sh", "--client", "codex")
        actual = self.migration_actions()
        self.assertEqual(preview["actions"]["migrated_files"], actual["migrated_files"])
        self.assertEqual(preview["actions"]["created_seed_files"], actual["created_seed_files"])
        state_destination = data / ".state" / "archive" / "notes.txt"
        self.assertEqual(state_destination.read_text(encoding="utf-8"), "Runtime notes.\n")
        self.assertTrue(state_source.is_file())

        write_text(state_source, "Revised source.\n")
        self.run_script("run-migrate.sh", "--client", "codex")
        repeated = self.migration_actions()
        self.assertFalse(repeated["migrated_files"])
        self.assertFalse(repeated["created_seed_files"])
        self.assertEqual(state_destination.read_text(encoding="utf-8"), "Runtime notes.\n")
        self.assertEqual(custom_seed.read_text(encoding="utf-8"), "Custom workflow.\n")

    def test_cleanup_selects_the_link_entry_without_removing_its_target(self) -> None:
        legacy = self.project / ".state"
        linked = self.case_root / "archived-state"
        write_text(linked / "note.txt", "Archived runtime note.\n")
        legacy.symlink_to(linked, target_is_directory=True)
        data = self.project / ".repo-fieldbook"
        state = data / ".state"
        backup = self.case_root / "verified-backup"
        args = argparse.Namespace(
            root=data,
            project_root=self.project,
            skill_root=REPO_ROOT,
            state_dir=state,
            report=state / "report.md",
            summary=state / "summary.json",
            actions=state / "actions.json",
            backup_dir=backup,
            client="codex",
            cleanup_legacy=True,
            dry_run=False,
        )
        before = tree_snapshot(linked)
        with patch.object(migrate_engine.shutil, "rmtree", side_effect=AssertionError("cleanup must only unlink")):
            self.assertEqual(migrate_engine.run(args), 0)
        self.assertFalse(legacy.is_symlink())
        self.assertEqual(tree_snapshot(linked), before)
        [saved_link] = backup.iterdir()
        self.assertTrue(saved_link.is_symlink())
        self.assertEqual(os.readlink(saved_link), str(linked))

    def test_cleanup_requires_verified_full_backup(self) -> None:
        source = self.project / ".state" / "runtime.bin"
        write_text(source, "Preserve when backup fails.\n")
        blocker = self.case_root / "backup-blocker"
        write_text(blocker, "not a directory\n")
        before = tree_snapshot(self.project)
        failed = self.run_script(
            "run-migrate.sh", "--client", "codex", "--cleanup-legacy",
            "--backup-dir", str(blocker / "child"), check=False,
        )
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(tree_snapshot(self.project), before)

        backup = self.case_root / "verified-backup"
        self.run_script("run-migrate.sh", "--client", "codex", "--cleanup-legacy", "--backup-dir", str(backup))
        self.assertFalse(source.exists())
        [saved] = backup.rglob("runtime.bin")
        destination = self.project / ".repo-fieldbook" / ".state" / source.name
        self.assertEqual(destination.read_bytes(), saved.read_bytes())
        self.assertEqual(destination.read_text(encoding="utf-8"), "Preserve when backup fails.\n")

    def test_cleanup_preview_refuses_overlapping_backup_before_any_writes(self) -> None:
        legacy = self.project / ".state"
        write_text(legacy / "note.txt", "Runtime note.\n")
        before = tree_snapshot(self.case_root)
        result = self.run_script(
            "run-migrate.sh", "--client", "codex", "--cleanup-legacy",
            "--dry-run", "--backup-dir", str(legacy / "backup"), check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("legacy path overlaps", result.stderr)
        self.assertEqual(tree_snapshot(self.case_root), before)
