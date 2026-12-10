from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from support import RepoFieldbookTestCase, REPO_ROOT, tree_snapshot, write_text


class AutomaticRefreshBoundaryTests(RepoFieldbookTestCase):
    def env(self, project=None):
        environment = super().env(project)
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        return environment

    def memory(self, project: Path) -> Path:
        data = project / ".repo-fieldbook"
        (data / ".state").mkdir(parents=True)
        write_text(
            data / "short-term/knowledge/example/content.md",
            "---\nid: example\ntype: knowledge\ntitle: Example\nstatus: draft\n"
            "created: 2026-09-08\nupdated: 2026-09-08\ntags: [fixture]\n---\n"
            "\n# Example\n\nSynthetic project fact.\n",
        )
        return data

    def bindings(self, project: Path) -> dict[str, str]:
        return {
            "REPO_FIELDBOOK_PROJECT_ROOT": str(project),
            "REPO_FIELDBOOK_DATA_ROOT": str(project / ".repo-fieldbook"),
            "REPO_FIELDBOOK_STATE_ROOT": str(project / ".repo-fieldbook/.state"),
        }

    def refresh(self, project: Path, *, overrides=None):
        environment = self.bindings(project)
        environment.update(overrides or {})
        return self.run_script(
            "maintain-project-state.sh", "--project-only", "--event", "self-improve", "--note", "Fixture capture",
            project=project, extra_env=environment, check=False,
        )

    def payload(self, project: Path, relative=".repo-fieldbook/short-term/knowledge/example/content.md"):
        command = f"*** Begin Patch\n*** Add File: {project / relative}\n+fixture\n*** End Patch"
        return {
            "cwd": str(project), "tool_name": "apply_patch",
            "tool_input": {"command": command}, "tool_response": {"success": True},
        }

    def test_project_only_refresh_preserves_instructions_and_missing_categories(self):
        data = self.memory(self.project)
        note = data / "short-term/knowledge/example/content.md"
        note_before = (note.read_bytes(), note.stat().st_mtime_ns)
        instructions = self.project / "AGENTS.md"
        write_text(instructions, "User-maintained project instructions.\n")
        instructions_before = (instructions.read_bytes(), instructions.stat().st_mtime_ns)

        result = self.refresh(self.project)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((data / "state.md").is_file())
        self.assertTrue((data / ".state/repo-fieldbook-user-data-graph.md").is_file())
        self.assertEqual((instructions.read_bytes(), instructions.stat().st_mtime_ns), instructions_before)
        self.assertEqual((note.read_bytes(), note.stat().st_mtime_ns), note_before)
        for category in ("knowledge", "decisions", "maxims", "pipelines",
                         "short-term/decisions", "short-term/maxims", "short-term/pipelines"):
            self.assertFalse((data / category).exists(), category)

    def test_hook_binds_actual_project_and_ignores_other_project_overrides(self):
        actual = self.case_root / "actual"
        other = self.case_root / "other"
        actual_data = self.memory(actual)
        self.memory(other)
        other_before = tree_snapshot(other)

        result = self.hook(
            "post-tool-use", self.payload(actual),
            extra_env=self.bindings(other),
        )

        self.assertEqual(result.stdout, "", result.stdout)
        self.assertEqual(tree_snapshot(other), other_before)
        self.assertTrue((actual_data / "state.md").is_file())
        self.assertNotIn(str(actual), (actual_data / "state.md").read_text())
        self.assertIn("User Data: `.repo-fieldbook/`", (actual_data / "state.md").read_text())
        self.assertTrue((actual_data / ".state/repo-fieldbook-user-data-graph.md").is_file())
        self.assertFalse((actual_data / "decisions").exists())

    def test_project_only_rejects_wrong_data_or_state_binding_before_writes(self):
        for variable, relative in (("REPO_FIELDBOOK_DATA_ROOT", ".repo-fieldbook"),
                                   ("REPO_FIELDBOOK_STATE_ROOT", ".repo-fieldbook/.state")):
            with self.subTest(variable=variable):
                actual = self.case_root / variable / "actual"
                other = self.case_root / variable / "other"
                self.memory(actual)
                self.memory(other)
                before = tree_snapshot(self.case_root)

                result = self.refresh(actual, overrides={variable: str(other / relative)})

                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertEqual(tree_snapshot(self.case_root), before)

    def test_project_only_rejects_redirected_memory_and_output_paths_before_writes(self):
        cases = (
            ("memory", ".repo-fieldbook", True),
            ("state-directory", ".repo-fieldbook/.state", True),
            ("state-file", ".repo-fieldbook/state.md", False),
            ("graph-file", ".repo-fieldbook/.state/repo-fieldbook-user-data-graph.md", False),
            ("ignore-file", ".repo-fieldbook/.state/.gitignore", False),
            ("lock-file", ".repo-fieldbook/.state/.maintain.lock", False),
            ("lock-directory", ".repo-fieldbook/.state/.maintain.lock.d", True),
        )
        for name, relative, directory in cases:
            with self.subTest(path=relative):
                actual = self.case_root / name / "actual"
                outside = self.case_root / name / "outside"
                self.memory(actual)
                self.memory(outside)
                target = actual / relative
                destination = outside / relative
                if directory:
                    destination.mkdir(parents=True, exist_ok=True)
                    if relative == ".repo-fieldbook":
                        target.rename(actual / "original-memory")
                    elif target.exists():
                        target.rmdir()
                else:
                    write_text(destination, "External file must remain unchanged.\n")
                target.symlink_to(destination, target_is_directory=directory)
                before = tree_snapshot(self.case_root)

                result = self.refresh(actual)

                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertEqual(tree_snapshot(self.case_root), before)

    def test_hook_rejects_state_link_to_existing_project_knowledge_without_writes(self):
        data = self.memory(self.project)
        existing_note = data / "knowledge/existing/content.md"
        write_text(existing_note, "Existing knowledge must not become generated state.\n")
        (data / "state.md").symlink_to(existing_note)
        before = tree_snapshot(self.case_root)

        result = self.hook("post-tool-use", self.payload(self.project))

        self.assertIn("refresh failed", result.stdout)
        self.assertEqual(tree_snapshot(self.case_root), before)

    def test_project_only_does_not_initialize_missing_memory_root(self):
        before = tree_snapshot(self.case_root)

        result = self.refresh(self.project)

        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(tree_snapshot(self.case_root), before)
        self.assertFalse((self.project / ".repo-fieldbook").exists())

    def test_unavailable_graph_generator_rejects_before_writes_or_placeholder(self):
        plugin = self.case_root / "plugin"
        shutil.copytree(str(REPO_ROOT / ".src"), str(plugin / ".src"))
        generator = plugin / ".src/scripts/generate-user-data-graph.sh"
        data = self.memory(self.project)
        outside = self.case_root / "existing-fact.md"
        write_text(outside, "Existing fact must never become a placeholder.\n")
        os.link(str(outside), str(data / ".state/repo-fieldbook-user-data-graph.md"))
        for unavailable in ("not executable", "missing"):
            with self.subTest(unavailable=unavailable):
                if unavailable == "missing":
                    generator.unlink()
                else:
                    generator.chmod(0o644)
                before = tree_snapshot(self.case_root)
                environment = self.env()
                environment.update(self.bindings(self.project))
                result = subprocess.run(
                    ["bash", str(plugin / ".src/scripts/maintain-project-state.sh"),
                     "--project-only", "--event", "self-improve"],
                    cwd=str(self.project), env=environment, capture_output=True, text=True,
                )
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn("graph generator", result.stderr)
                self.assertEqual(tree_snapshot(self.case_root), before)

    def test_project_only_rejects_shared_in_place_outputs_before_writes(self):
        for name in (".gitignore", ".maintain.lock"):
            with self.subTest(name=name):
                actual = self.case_root / name / "actual"
                data = self.memory(actual)
                existing_note = data / "knowledge/existing/content.md"
                write_text(existing_note, "Existing knowledge must not be truncated through a hard link.\n")
                os.link(str(existing_note), str(data / ".state" / name))
                before = tree_snapshot(self.case_root)

                result = self.refresh(actual)

                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn("hard link", result.stderr)
                self.assertEqual(tree_snapshot(self.case_root), before)

    def test_project_only_does_not_initialize_missing_state_root(self):
        (self.project / ".repo-fieldbook").mkdir()
        before = tree_snapshot(self.case_root)

        result = self.refresh(self.project)

        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(tree_snapshot(self.case_root), before)
        self.assertFalse((self.project / ".repo-fieldbook/.state").exists())

    def test_non_memory_or_non_patch_tools_leave_project_state_unchanged(self):
        self.memory(self.project)
        other = self.case_root / "other"
        self.memory(other)
        ordinary_patch = self.payload(self.project, "src/main.py")
        unrelated_tool = {**self.payload(self.project), "tool_name": "Bash"}
        for payload in (ordinary_patch, unrelated_tool):
            with self.subTest(tool_name=payload["tool_name"]):
                before = tree_snapshot(self.case_root)

                result = self.hook(
                    "post-tool-use", payload,
                    extra_env=self.bindings(other),
                )

                self.assertEqual(result.stdout, "")
                self.assertEqual(tree_snapshot(self.case_root), before)
