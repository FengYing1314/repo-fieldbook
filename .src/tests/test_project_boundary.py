from __future__ import annotations

import subprocess
from pathlib import Path

from support import RepoFieldbookTestCase, hook_runtime, tree_snapshot, write_text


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

        result = self.hook("codex", "session-start", {"cwd": str(cwd)})
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")

        self.run_script(
            "init-project-data.sh", "--client", "codex", project=cwd,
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
