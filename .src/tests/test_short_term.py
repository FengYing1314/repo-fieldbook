from __future__ import annotations

import datetime as dt
import json
import os
import unittest

from support import RepoFieldbookTestCase, write_text


class ShortTermTests(RepoFieldbookTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.data = self.project / ".repo-fieldbook"
        self.today = dt.datetime.now(dt.timezone.utc).date()
        self.init()

    def note(self, topic: str, days_ago: int, tags: str = "[fixture]", quote: str = "") -> None:
        created = self.today - dt.timedelta(days=days_ago)
        write_text(
            self.data / "short-term/knowledge" / topic / "content.md",
            f"---\nid: {topic}\ntype: knowledge\ntitle: {topic}\nstatus: draft\n"
            f"created: {quote}{created}{quote}\nupdated: {self.today}\ntags: {tags}\n---\n\n# Fixture\n",
        )

    def doctor(self, *, check: bool = True):
        return self.run_script("run-doctor.sh", "--strict", check=check)

    def test_review_age_agrees_for_quoted_dates_and_exact_seed_tags(self) -> None:
        self.note("quoted", 7, quote='"')
        self.note("reseed", 8, tags="[reseed]", quote="'")
        self.note("inline-seed", 14, tags='["seed", example]')
        self.note("block-seed", 14, tags="\n  - example\n  - 'seed'\n  - second")
        self.note("fresh", 0)

        self.doctor()
        hook = self.hook("session-start", self.fixture("codex-session-start.json"))
        self.assertIn("2 of 3 short-term item(s)", json.loads(hook.stdout)["hookSpecificOutput"]["additionalContext"])
        state = (self.data / "state.md").read_text(encoding="utf-8")
        self.assertIn("- Total: 3\n", state)
        self.assertIn("- Due for refine: 2", state)

        report = (self.data / ".state/repo-fieldbook-doctor-report.md").read_text(encoding="utf-8")
        reminders = [line for line in report.splitlines() if "| short_term_due_refine |" in line]
        self.assertEqual(len(reminders), 2)
        self.assertTrue(all("| INFO |" in line for line in reminders))
        for topic in ("quoted", "reseed"):
            self.assertIn(f"short-term/knowledge/{topic}/content.md", "\n".join(reminders))
        graph = self.run_script("generate-user-data-graph.sh", "--root", ".repo-fieldbook").stdout
        for topic in ("inline-seed", "block-seed", "fresh", "quoted", "reseed"):
            self.assertIn(f"short-term/knowledge/{topic}/content.md", graph)

    def test_doctor_distinguishes_an_aged_target_from_a_missing_target(self) -> None:
        self.note("aging", 8)
        self.note("fresh", 0)
        pipeline = self.data / "pipelines/run-when-committing.md"
        initial_pipeline = (
            "---\nid: commit\ntype: pipeline\ntitle: Commit\nstatus: active\n"
            f"created: {self.today}\nupdated: {self.today}\ntags: [fixture]\n---\n"
            "[[knowledge/aging/content]]\n"
        )
        write_text(pipeline, initial_pipeline)
        aged = self.data / "short-term/knowledge/aging/content.md"
        write_text(aged, aged.read_text(encoding="utf-8") + "[[knowledge/fresh/content]]\n")
        self.doctor()
        graph = (self.data / ".state/repo-fieldbook-user-data-graph.md").read_text(encoding="utf-8")
        self.assertIn("short-term/knowledge/aging/content.md", graph)
        self.assertIn("- Links resolved: 2", graph)
        self.assertIn("- Links unresolved: 0", graph)

        write_text(pipeline, initial_pipeline + "\n[[knowledge/missing/content]]\n")
        doctor = self.doctor(check=False)
        self.assertEqual(doctor.returncode, 3, doctor.stdout)
        report = (self.data / ".state/repo-fieldbook-doctor-report.md").read_text(encoding="utf-8")
        self.assertIn("Unresolved link [[knowledge/missing/content]]", report)
        self.assertNotIn("Unresolved link [[knowledge/aging/content]]", report)

    def test_graph_keeps_both_layers_without_guessing_ambiguous_links(self) -> None:
        self.note("same", 9)
        write_text(self.data / "knowledge/same/content.md", "# Long-term\n")
        write_text(
            self.data / "decisions/choice.md",
            "[[knowledge/same/content]]\n[[/knowledge/same/content.md]]\n"
            "[[../short-term/knowledge/same/content#detail|draft]]\n",
        )
        graph = self.run_script("generate-user-data-graph.sh").stdout
        self.assertIn('"knowledge/same/content.md"', graph)
        self.assertIn('"short-term/knowledge/same/content.md"', graph)
        self.assertIn("- Notes scanned: 3", graph)
        self.assertIn("- Links resolved: 2", graph)
        self.assertIn("- Links unresolved: 1", graph)
        self.assertIn("`decisions/choice.md` -> `[[knowledge/same/content]]`", graph)

    @unittest.skipIf(os.name != "posix" or os.geteuid() == 0, "需要普通用户的目录权限语义")
    def test_incomplete_scan_never_reports_a_clean_store(self) -> None:
        self.note("age", 8)
        self.note("private", 9)
        self.doctor()
        for path, mode in ((self.data / "short-term", 0), (self.data / "short-term/knowledge/private", 0o400)):
            with self.subTest(path=path):
                original = path.stat().st_mode
                try:
                    path.chmod(mode)
                    for args in ([], ["--skip-maintain-state"]):
                        result = self.run_script("run-doctor.sh", "--strict", *args, check=False)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertNotIn("Doctor completed", result.stdout)
                    hook = self.hook("session-start", self.fixture("codex-session-start.json"))
                    self.assertIn("incomplete", hook.stdout)
                    self.assertNotIn("private", hook.stdout)
                finally:
                    path.chmod(original)

    def test_existing_user_index_and_dated_pipeline_are_valid(self) -> None:
        write_text(self.data / "maxims/custom.md", "# Project index\n")
        write_text(self.data / "pipelines/run-when-exporting.migrated.20250201T123456Z.abcdef1234.md",
                   "---\nid: export\ntype: pipeline\ntitle: Export\nstatus: active\n"
                   f"created: {self.today}\nupdated: {self.today}\ntags: [test]\n---\n")
        self.doctor()

    def test_attachments_and_redirects_are_not_notes(self) -> None:
        self.note("probe", 0)
        folder = self.data / "short-term/knowledge/probe"
        write_text(folder / "source/raw.md", "[[not-a-note]]")
        foreign = self.case_root / "foreign.md"
        write_text(foreign, "---\ncreated: 2020-01-01\n---\n[[foreign]]")
        (folder / "external.md").symlink_to(foreign)
        self.doctor()
        self.assertIn("- Total: 1", (self.data / "state.md").read_text())
        graph = (self.data / ".state/repo-fieldbook-user-data-graph.md").read_text()
        self.assertIn("- Notes scanned: 1", graph)
        self.assertIn("- Links unresolved: 0", graph)

    def test_refresh_excludes_derived_state_and_host_path(self) -> None:
        self.doctor()
        self.assertNotIn(str(self.project), (self.data / "state.md").read_text(encoding="utf-8"))
        graph = (self.data / ".state/repo-fieldbook-user-data-graph.md").read_text(encoding="utf-8")
        self.assertIn("- Notes scanned: 0", graph)
