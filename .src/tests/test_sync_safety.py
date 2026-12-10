from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

from support import RepoFieldbookTestCase, repo_fieldbook_core, tree_snapshot, write_text


class SyncSafetyTests(RepoFieldbookTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.init_with_routes()
        self.data_root = self.project / ".repo-fieldbook"

    def deny_directory_write(self, directory):
        original_access = os.access

        def check_access(path, mode):
            if path == directory and mode & os.W_OK:
                return False
            return original_access(path, mode)

        return patch.object(repo_fieldbook_core.os, "access", side_effect=check_access)

    def test_sync_links_to_the_selected_data_root(self) -> None:
        relative_root = "workspace/project notes"
        pipeline = "pipelines/run-when-committing.md"
        write_text(self.project / relative_root / pipeline, "Custom workflow.\n")

        self.run_script(
            "sync-instructions.sh",
            extra_env={"REPO_FIELDBOOK_DATA_ROOT": relative_root},
        )

        guidance = (self.project / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn(f"`{relative_root}/{pipeline}`", guidance)
        self.assertNotIn("`.repo-fieldbook/pipelines/", guidance)

    def test_unchanged_read_only_target_does_not_block_another_update(self) -> None:
        read_only = self.project / "shared" / "AGENTS.md"
        block = repo_fieldbook_core.instruction_block(repo_fieldbook_core.instruction_routes(self.data_root))
        write_text(read_only, block)
        read_only.parent.chmod(0o555)
        read_only.chmod(0o444)
        other = self.project / "AGENTS.md"
        write_text(other, "User instructions\n")
        before = tree_snapshot(read_only.parent)
        try:
            with self.deny_directory_write(read_only.parent):
                results = repo_fieldbook_core.sync_instruction_targets(self.data_root, [read_only, other])
                repeated = repo_fieldbook_core.sync_instruction_targets(self.data_root, [read_only])
            self.assertEqual(results, [(read_only, "unchanged"), (other, "updated")])
            self.assertEqual(repeated, [(read_only, "unchanged")])
            self.assertEqual(tree_snapshot(read_only.parent), before)
        finally:
            read_only.parent.chmod(0o755)

    def test_changed_read_only_target_rejects_every_write(self) -> None:
        first = self.project / "AGENTS.md"
        second = self.project / "shared" / "AGENTS.md"
        write_text(first, "First user instructions\n")
        write_text(second, "Second user instructions\n")
        before = tree_snapshot(self.project)
        with self.deny_directory_write(second.parent):
            with self.assertRaises(repo_fieldbook_core.InstructionSyncError) as error:
                repo_fieldbook_core.sync_instruction_targets(self.data_root, [first, second])
        self.assertIn("Preflight failed", str(error.exception))
        self.assertIn(str(second), str(error.exception))
        self.assertEqual(tree_snapshot(self.project), before)

    def test_parent_and_child_targets_reject_both_orders_without_writes(self) -> None:
        parent = self.project / "AGENTS.md"
        child = parent / "AGENTS.md"
        for targets in ([parent, child], [child, parent]):
            with self.subTest(targets=targets):
                before = tree_snapshot(self.project)
                arguments = [argument for target in targets for argument in ("--file", str(target))]
                result = self.run_script("sync-instructions.sh", *arguments, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("parent directory", result.stderr)
                self.assertIn("No instruction files were written", result.stderr)
                self.assertEqual(tree_snapshot(self.project), before)

    def test_parent_conflicts_are_checked_after_resolving_directory_links(self) -> None:
        actual = self.project / "actual"
        actual.mkdir()
        alias = self.project / "alias"
        alias.symlink_to(actual, target_is_directory=True)
        parent = actual / "AGENTS.md"
        child = alias / "AGENTS.md" / "AGENTS.override.md"
        before = tree_snapshot(self.project)
        with self.assertRaises(repo_fieldbook_core.InstructionSyncError):
            repo_fieldbook_core.sync_instruction_targets(self.data_root, [child, parent])
        self.assertEqual(tree_snapshot(self.project), before)

    def test_removed_selectors_fail_without_writing_any_target(self) -> None:
        agents = self.project / "AGENTS.md"
        write_text(agents, "User instructions\n")
        before = tree_snapshot(self.project)

        for flag in ("--target", "--client"):
            with self.subTest(flag=flag):
                result = self.run_script(
                    "sync-instructions.sh", flag, "codex", "--file", str(agents), check=False,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"Unknown argument: {flag}", result.stderr)
                self.assertEqual(tree_snapshot(self.project), before)

    def test_default_sync_ignores_inherited_client_selection(self) -> None:
        self.run_script("sync-instructions.sh", extra_env={"REPO_FIELDBOOK_CLIENT": "claude"})
        agents = self.project / "AGENTS.md"
        self.assertIn(repo_fieldbook_core.INSTRUCTION_START, agents.read_text(encoding="utf-8"))
        self.assertFalse((self.project / "CLAUDE.md").exists())

    def test_default_sync_prefers_codex_override_even_when_empty(self) -> None:
        agents = self.project / "AGENTS.md"
        write_text(agents, "Base instructions\n")
        override = self.project / "AGENTS.override.md"

        for contents in ("Override instructions\n", "", " \n"):
            with self.subTest(contents=contents):
                write_text(override, contents)
                self.run_script("sync-instructions.sh")
                self.assertEqual(agents.read_text(encoding="utf-8"), "Base instructions\n")
                self.assertIn(repo_fieldbook_core.INSTRUCTION_START, override.read_text(encoding="utf-8"))

        override.unlink()
        self.run_script("sync-instructions.sh")
        self.assertIn(repo_fieldbook_core.INSTRUCTION_START, agents.read_text(encoding="utf-8"))

    def test_invalid_default_override_does_not_update_agents(self) -> None:
        write_text(self.project / "AGENTS.md", "Base instructions\n")
        outside = self.case_root / "other" / "AGENTS.md"
        write_text(outside, "Other project instructions\n")
        (self.project / "AGENTS.override.md").symlink_to(outside)
        before = tree_snapshot(self.case_root)

        result = self.run_script("sync-instructions.sh", check=False)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("outside the owning project", result.stderr)
        self.assertEqual(tree_snapshot(self.case_root), before)

    def test_targets_and_resolved_aliases_require_codex_instruction_names(self) -> None:
        agents = self.project / "AGENTS.md"
        write_text(agents, "User instructions\n")
        claude_notes = self.project / "CLAUDE.local.md"
        write_text(claude_notes, "Other client instructions\n")
        alias = self.project / "AGENTS.override.md"
        alias.symlink_to(claude_notes)
        before = tree_snapshot(self.project)

        for target in (claude_notes, alias):
            with self.subTest(target=target):
                result = self.run_script(
                    "sync-instructions.sh", "--file", str(agents), "--file", str(target), check=False,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("target must be AGENTS.md or AGENTS.override.md", result.stderr)
                self.assertEqual(tree_snapshot(self.project), before)

    def test_explicit_internal_symlink_to_codex_instructions_is_preserved(self) -> None:
        instructions = self.project / "shared" / "AGENTS.md"
        write_text(instructions, "User instructions\n")
        alias = self.project / "AGENTS.override.md"
        alias.symlink_to(instructions)

        self.run_script("sync-instructions.sh", "--file", alias.name)

        self.assertTrue(alias.is_symlink())
        self.assertIn(repo_fieldbook_core.INSTRUCTION_START, instructions.read_text(encoding="utf-8"))

    def test_unbound_targets_reject_batch_before_any_instruction_file_read(self) -> None:
        agents = self.project / "AGENTS.md"
        write_text(agents, "User instructions\n")
        outside = self.case_root / "other" / "AGENTS.md"
        write_text(outside, "Other project instructions\n")
        outside_alias = outside.parent / "AGENTS.override.md"
        outside_alias.symlink_to(agents)
        in_project_alias = self.project / "outside" / "AGENTS.md"
        in_project_alias.parent.mkdir()
        in_project_alias.symlink_to(outside)
        nested_git = self.project / "nested git" / "AGENTS.md"
        write_text(nested_git.parent / ".git", "gitdir: /unknown worktree metadata\n")
        nested_data = self.project / "nested memory" / "AGENTS.md"
        (nested_data.parent / ".repo-fieldbook").mkdir(parents=True)
        nested_alias = self.project / "AGENTS.override.md"
        write_text(nested_data, "Nested project instructions\n")
        nested_alias.symlink_to(nested_data)
        before = tree_snapshot(self.case_root)

        for target in (outside, outside_alias, in_project_alias, nested_git, nested_data, nested_alias):
            with self.subTest(target=target):
                with patch.object(Path, "read_bytes", autospec=True) as read_bytes:
                    with self.assertRaises(repo_fieldbook_core.InstructionSyncError) as error:
                        repo_fieldbook_core.sync_instruction_targets(self.data_root, [agents, target])
                    read_bytes.assert_not_called()
                self.assertRegex(str(error.exception), "outside the owning project|inside a nested project")
                self.assertEqual(tree_snapshot(self.case_root), before)

    def test_sync_only_writes_instructions_with_redirected_state(self) -> None:
        target = self.project / "AGENTS.md"
        relative_target = target.relative_to(self.case_root).as_posix()
        state = self.data_root / ".state"
        foreign_state = self.case_root / "other" / ".repo-fieldbook" / ".state"
        marker_name = "repo-fieldbook-session-marker.json"
        marker = state / marker_name
        foreign_marker = foreign_state / marker_name
        write_text(marker, '{"local": "preserve"}\n')
        write_text(foreign_marker, '{"other": "preserve"}\n')

        for redirect, destination in ((state, foreign_state), (marker, foreign_marker)):
            with self.subTest(redirect=redirect.name):
                write_text(target, "User instructions\n")
                backup = redirect.with_name(f"saved-{redirect.name}")
                redirect.rename(backup)
                redirect.symlink_to(destination, target_is_directory=destination.is_dir())
                try:
                    before = tree_snapshot(self.case_root)

                    result = self.run_script("sync-instructions.sh")

                    self.assertIn("AGENTS.md: updated", result.stdout)
                    self.assertEqual(result.stderr, "")
                    self.assertIn(repo_fieldbook_core.INSTRUCTION_START, target.read_text(encoding="utf-8"))
                    after = tree_snapshot(self.case_root)
                    self.assertEqual(
                        [item for item in after if item[0] != relative_target],
                        [item for item in before if item[0] != relative_target],
                    )
                finally:
                    redirect.unlink()
                    backup.rename(redirect)
