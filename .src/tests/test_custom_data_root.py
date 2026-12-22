from __future__ import annotations

import json

from support import RepoFieldbookTestCase, hook_runtime, tree_snapshot, write_text


class CustomDataRootTests(RepoFieldbookTestCase):
    def test_equivalent_default_roots_keep_host_health_checks_current(self) -> None:
        self.init()
        data = self.project / ".repo-fieldbook"
        for client in ("antigravity", "dsh"):
            for root in (".repo-fieldbook/", "./.repo-fieldbook"):
                with self.subTest(client=client, root=root):
                    self.run_script("run-doctor.sh", "--strict", "--" + client, "--root", root)
                    summary = json.loads((data / ".state" / f"repo-fieldbook-{client}-doctor-summary.json").read_text())
                    self.assertEqual(summary["status"], "PASS")
                    self.assertIsNone(hook_runtime.session_semantics(self.project, summary["skill_version"], client=client))
                    self.assertEqual(summary["data_root"], str(data))

    def test_doctor_requires_distinct_output_and_directory_paths_before_writes(self) -> None:
        before = tree_snapshot(self.project)
        for arguments in (
            ("--report", ".repo-fieldbook/state.md"),
            ("--state-dir", ".repo-fieldbook/state.md"),
            ("--state-dir", ".repo-fieldbook/uncreated/../state.md"),
        ):
            with self.subTest(arguments=arguments):
                result = self.run_script("run-doctor.sh", *arguments, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(tree_snapshot(self.project), before)

    def test_lifecycle_rejects_parent_segments_before_creating_directories(self) -> None:
        outside = self.case_root / "outside-state"
        write_text(outside / "protected-content", "other project\n")
        data = self.project / ".repo-fieldbook"
        data.mkdir()
        (data / ".state").symlink_to(outside, target_is_directory=True)
        before = tree_snapshot(self.case_root)
        state_dir = "uncreated/../.repo-fieldbook/.state"
        for command, environment in (
            (("run-doctor.sh", "--state-dir", state_dir), {}),
            (("init-project-data.sh",), {"REPO_FIELDBOOK_STATE_ROOT": state_dir}),
            (("run-doctor.sh", "--root", "uncreated/../.repo-fieldbook"), {}),
        ):
            with self.subTest(command=command, environment=environment):
                result = self.run_script(*command, extra_env=environment, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("must not contain '..'", result.stderr)
                self.assertEqual(tree_snapshot(self.case_root), before)

    def test_invalid_explicit_project_root_never_falls_back_to_current_directory(self) -> None:
        before = tree_snapshot(self.project)
        environment = {"REPO_FIELDBOOK_PROJECT_ROOT": str(self.project / "missing-project")}
        for command in (
            ("init-project-data.sh",),
            ("run-doctor.sh",),
            ("maintain-project-state.sh", "--event", "doctor"),
            ("repo-fieldbook-session-marker.sh", "--event", "init"),
        ):
            with self.subTest(command=command):
                result = self.run_script(*command, extra_env=environment, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Invalid REPO_FIELDBOOK_PROJECT_ROOT", result.stderr)
                self.assertEqual(tree_snapshot(self.project), before)

    def test_lifecycle_rejects_redirected_data_state_and_marker_outputs_before_writing(self) -> None:
        for target in ("data", "state-parent", "marker", "lock", "ignore"):
            with self.subTest(target=target):
                project = self.project / target
                outside = self.case_root / f"outside-{target}"
                write_text(outside / "protected-content", "other project\n")
                data = project / ".repo-fieldbook"
                state = data / ".state"
                state.mkdir(parents=True)
                environment = {}
                if target == "data":
                    link = project / "notes"
                    link.symlink_to(outside, target_is_directory=True)
                    environment["REPO_FIELDBOOK_DATA_ROOT"] = str(link)
                elif target == "state-parent":
                    link = project / "runtime-parent"
                    link.symlink_to(outside, target_is_directory=True)
                    environment["REPO_FIELDBOOK_STATE_ROOT"] = str(link / "nested-state")
                else:
                    filename = {
                        "marker": "repo-fieldbook-session-marker.json",
                        "lock": ".marker.lock",
                        "ignore": ".gitignore",
                    }[target]
                    (state / filename).symlink_to(outside / "protected-content")

                before = tree_snapshot(self.case_root)
                for command in (
                    ("repo-fieldbook-session-marker.sh", "--event", "init"),
                    ("init-project-data.sh",),
                    ("run-doctor.sh", "--skip-maintain-state"),
                ):
                    with self.subTest(command=command):
                        result = self.run_script(*command, project=project, extra_env=environment, check=False)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn("Refused lifecycle write", result.stderr)
                        self.assertEqual(tree_snapshot(self.case_root), before)

    def test_selected_store_refresh_preflights_all_outputs(self) -> None:
        for relative in ("state.md", ".state/.maintain.lock", ".state/.gitignore",
                         ".state/repo-fieldbook-user-data-graph.md"):
            with self.subTest(path=relative):
                store = self.project / ("store-" + relative.replace("/", "-"))
                target = store / relative
                target.parent.mkdir(parents=True)
                outside = self.case_root / "protected"
                write_text(outside, "outside\n")
                target.symlink_to(outside)
                before = tree_snapshot(self.case_root)
                result = self.run_script("maintain-project-state.sh", "--event", "self-improve",
                                         extra_env={"REPO_FIELDBOOK_DATA_ROOT": str(store)}, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Refused lifecycle write", result.stderr)
                self.assertEqual(tree_snapshot(self.case_root), before)

    def test_init_rejects_redirected_category_paths_before_writing(self) -> None:
        for relative_path in ("knowledge", "short-term/knowledge"):
            with self.subTest(path=relative_path):
                outer_name = relative_path.replace("/", "-")
                project = self.project / outer_name
                outside = self.case_root / f"outside-{outer_name}"
                write_text(outside / "protected-content", "other project\n")
                target = project / ".repo-fieldbook" / relative_path
                target.parent.mkdir(parents=True)
                target.symlink_to(outside, target_is_directory=True)

                before = tree_snapshot(self.case_root)
                result = self.run_script("init-project-data.sh", project=project, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Refused lifecycle write", result.stderr)
                self.assertEqual(tree_snapshot(self.case_root), before)

    def test_doctor_rejects_redirected_output_before_writing_any_reports(self) -> None:
        for filename in (
            ".doctor.lock",
            "repo-fieldbook-doctor-report.md",
            "repo-fieldbook-doctor-summary.json",
            "repo-fieldbook-structure-scan.json",
            "repo-fieldbook-frontmatter-scan.json",
            "repo-fieldbook-user-data-graph.md",
            "repo-fieldbook-session-marker.json",
        ):
            with self.subTest(output=filename):
                project = self.project / filename
                state = project / ".repo-fieldbook/.state"
                state.mkdir(parents=True)
                outside = self.case_root / f"outside-{filename}"
                write_text(outside, "other project\n")
                (state / filename).symlink_to(outside)

                before = tree_snapshot(self.case_root)
                result = self.run_script("run-doctor.sh", "--skip-maintain-state", project=project, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Refused lifecycle write", result.stderr)
                self.assertEqual(tree_snapshot(self.case_root), before)

    def test_relative_root_keeps_doctor_in_the_selected_directory(self) -> None:
        work_dir = self.project / "nested"
        work_dir.mkdir()
        data_root = work_dir / "project notes"
        state_dir = data_root / ".state"
        default_root = self.project / ".repo-fieldbook"
        write_text(default_root / "knowledge/local/content.md", "# Existing notes\n")
        default_snapshot = tree_snapshot(default_root)
        environment = {
            "REPO_FIELDBOOK_PROJECT_ROOT": "..",
            "REPO_FIELDBOOK_DATA_ROOT": "unused notes",
        }

        self.run_script(
            "init-project-data.sh", project=work_dir,
            extra_env={**environment, "REPO_FIELDBOOK_DATA_ROOT": str(data_root)},
        )
        marker_path = state_dir / "repo-fieldbook-session-marker.json"
        self.assertEqual(json.loads(marker_path.read_text())["last_event"], "init")

        self.run_script(
            "run-doctor.sh", "--root", data_root.name, "--strict", project=work_dir, extra_env=environment,
        )

        self.assertTrue((state_dir / "repo-fieldbook-doctor-report.md").is_file())
        self.assertTrue((state_dir / "repo-fieldbook-doctor-summary.json").is_file())
        self.assertTrue((state_dir / "repo-fieldbook-user-data-graph.md").is_file())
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
        ignore_path = state_dir / ".gitignore"
        ignore_contents = "# Existing runtime rules\n*\n!keep.md\n"
        write_text(ignore_path, ignore_contents)

        self.run_script(
            "init-project-data.sh", extra_env={**environment, "REPO_FIELDBOOK_STATE_ROOT": state_dir.name},
        )
        self.run_script("run-doctor.sh", "--state-dir", state_dir.name, "--strict", extra_env=environment)

        self.assertTrue((state_dir / "repo-fieldbook-doctor-summary.json").is_file())
        self.assertTrue((state_dir / "repo-fieldbook-user-data-graph.md").is_file())
        self.assertEqual(ignore_path.read_text(), ignore_contents)
        marker = json.loads((state_dir / "repo-fieldbook-session-marker.json").read_text())
        self.assertEqual(marker["last_event"], "doctor")
        self.assertEqual(marker["project_root"], str(self.project))
        self.assertEqual(marker["self_check_version"], marker["skill_version"])
        state = (data_root / "state.md").read_text()
        self.assertIn("- Runtime State: `runtime files/`", state)
        self.assertIn("`runtime files/repo-fieldbook-user-data-graph.md`", state)
        self.assertFalse((data_root / ".state").exists())
        self.assertFalse((self.project / ".repo-fieldbook").exists())
        self.assertFalse((self.project / "unused runtime").exists())
