from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

from support import REPO_ROOT, RepoFieldbookTestCase, hook_runtime, tree_snapshot, write_json, write_text


class ProjectBoundaryTests(RepoFieldbookTestCase):
    def run_git(self, cwd: Path, *args: str) -> None:
        subprocess.run(
            ["git", *args], cwd=str(cwd), env=self.env(), text=True, capture_output=True, check=True,
        )

    def shell_project_root(self, cwd: Path) -> Path:
        environment = self.env()
        environment.pop("REPO_FIELDBOOK_PROJECT_ROOT")
        result = subprocess.run(
            [
                "bash", "-c",
                'source "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/lib.sh"; project_root "$1"',
                "project-root", str(cwd),
            ],
            env=environment, text=True, capture_output=True, check=True,
        )
        return Path(result.stdout.strip())

    def test_init_and_hook_respect_independent_nested_repository(self) -> None:
        self.run_git(self.project, "init")
        parent_memory = self.project / ".repo-fieldbook"
        write_text(parent_memory / "knowledge/parent/content.md", "父项目笔记\n")
        before = tree_snapshot(parent_memory)
        child = self.project / "独立仓库"
        cwd = child / "src"
        cwd.mkdir(parents=True)
        self.run_git(child, "init")

        result = self.hook("session-start", {"cwd": str(cwd)})
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")

        self.run_script(
            "init-project-data.sh", project=cwd,
            extra_env={"REPO_FIELDBOOK_PROJECT_ROOT": ""},
        )
        self.assertTrue((child / ".repo-fieldbook/state.md").is_file())
        self.assertFalse((cwd / ".repo-fieldbook").exists())
        self.assertEqual(tree_snapshot(parent_memory), before)
        self.assertEqual(hook_runtime.find_repo_fieldbook_project(cwd), child.resolve())

    def test_nearest_marker_within_same_worktree_still_wins(self) -> None:
        self.run_git(self.project, "init")
        (self.project / ".repo-fieldbook").mkdir()
        subproject = self.project / "子目录"
        (subproject / ".repo-fieldbook").mkdir(parents=True)
        cwd = subproject / "src"
        cwd.mkdir()

        self.assertEqual(self.shell_project_root(cwd), subproject.resolve())
        self.assertEqual(hook_runtime.find_repo_fieldbook_project(cwd), subproject.resolve())

    def test_native_hook_stops_discovery_at_redirected_memory(self) -> None:
        self.run_git(self.project, "init")
        (self.project / ".repo-fieldbook").mkdir()
        nested = self.project / "nested"
        nested.mkdir()
        outside = self.case_root / "other-project" / ".repo-fieldbook"
        outside.mkdir(parents=True)
        (nested / ".repo-fieldbook").symlink_to(outside, target_is_directory=True)

        self.assertIsNone(hook_runtime.find_repo_fieldbook_project(nested))
        for event in ("session-start", "subagent-start"):
            with self.subTest(event=event):
                result = self.hook(event, {"cwd": str(nested)})
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, "")

    def test_native_hook_stops_discovery_when_a_marker_cannot_be_checked(self) -> None:
        (self.project / ".repo-fieldbook").mkdir()
        nested = self.project / "nested"
        nested.mkdir()
        real_lstat = Path.lstat
        for name in (".repo-fieldbook", ".git"):
            with self.subTest(name=name):
                blocked = nested / name

                def lstat(path):
                    if path == blocked:
                        raise PermissionError("fixture marker is inaccessible")
                    return real_lstat(path)

                with patch.object(Path, "lstat", lstat):
                    self.assertIsNone(hook_runtime.find_repo_fieldbook_project(nested))

        self.assertIsNone(hook_runtime.find_repo_fieldbook_project(nested / "missing"))

    def test_session_start_skips_redirected_state_directory_and_marker(self) -> None:
        foreign_marker = self.case_root / "outside" / hook_runtime.SESSION_MARKER
        write_json(foreign_marker, {"initialized": True, "self_check_version": "foreign-version"})
        for target in ("state-directory", "marker"):
            with self.subTest(target=target):
                workspace = self.project / target
                state = workspace / ".repo-fieldbook/.state"
                if target == "state-directory":
                    state.parent.mkdir(parents=True)
                    state.symlink_to(foreign_marker.parent, target_is_directory=True)
                else:
                    state.mkdir(parents=True)
                    (state / hook_runtime.SESSION_MARKER).symlink_to(foreign_marker)

                result = self.hook("session-start", {"cwd": str(workspace)})
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, "")

    def test_session_start_ages_only_project_owned_short_term_notes(self) -> None:
        version = json.loads((REPO_ROOT / ".src/manifest.json").read_text())["version"]
        foreign_note = self.case_root / "outside" / "knowledge/old.md"
        write_text(foreign_note, "---\ncreated: 2020-01-01\n---\n# Other project draft\n")
        for target in ("directory", "note"):
            with self.subTest(target=target):
                workspace = self.project / target
                data = workspace / ".repo-fieldbook"
                write_json(
                    data / ".state" / hook_runtime.SESSION_MARKER,
                    {"initialized": True, "self_check_version": version},
                )
                short_term = data / "short-term"
                if target == "directory":
                    short_term.symlink_to(foreign_note.parent.parent, target_is_directory=True)
                else:
                    short_term.mkdir()
                    (short_term / "old.md").symlink_to(foreign_note)

                result = self.hook("session-start", {"cwd": str(workspace)})
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, "")

    def test_git_file_and_physical_project_path_preserve_boundary(self) -> None:
        self.run_git(self.project, "init")
        (self.project / ".repo-fieldbook").mkdir()
        worktree = self.project / "独立工作树"
        cwd = worktree / "src"
        cwd.mkdir(parents=True)
        self.run_git(worktree, "init", "--separate-git-dir", str(self.case_root / "git-worktree-data"))
        self.assertTrue((worktree / ".git").is_file())

        alias = self.project / "源码别名"
        alias.symlink_to(cwd, target_is_directory=True)

        self.assertEqual(self.shell_project_root(alias), worktree.resolve())
        self.assertIsNone(hook_runtime.find_repo_fieldbook_project(alias))

    def test_non_git_project_still_uses_a_nearby_marker(self) -> None:
        (self.project / ".repo-fieldbook").mkdir()
        cwd = self.project / "src"
        cwd.mkdir()

        self.assertEqual(self.shell_project_root(cwd), self.project.resolve())
        self.assertEqual(hook_runtime.find_repo_fieldbook_project(cwd), self.project.resolve())
