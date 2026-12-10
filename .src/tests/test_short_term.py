from __future__ import annotations

import datetime as dt
import json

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
        return self.run_script("run-doctor.sh", "--client", "codex", "--strict", check=check)

    def test_expiration_agrees_for_quoted_dates_and_exact_seed_tags(self) -> None:
        self.note("quoted", 7, quote='"')
        self.note("reseed", 8, tags="[reseed]", quote="'")
        self.note("inline-seed", 14, tags='["seed", example]')
        self.note("block-seed", 14, tags="\n  - example\n  - 'seed'\n  - second")
        self.note("fresh", 0)

        self.doctor()
        hook = self.hook("codex", "session-start", self.fixture("codex-session-start.json"))
        self.assertIn("2 of 3 short-term item(s)", json.loads(hook.stdout)["hookSpecificOutput"]["additionalContext"])
        state = (self.data / "state.md").read_text(encoding="utf-8")
        self.assertIn("- Total: 3\n", state)
        self.assertIn("- Due for refine: 2", state)

        report = (self.data / ".state/repo-fieldbook-doctor-report.md").read_text(encoding="utf-8")
        should_fix = report.split("## 3) Should Fix\n", 1)[1].split("\n## ", 1)[0]
        self.assertEqual(should_fix.count("Short-term item due for refine"), 2)
        self.assertIn("short-term/knowledge/quoted/content.md", should_fix)
        self.assertIn("short-term/knowledge/reseed/content.md", should_fix)
        graph = self.run_script("generate-user-data-graph.sh", "--root", ".repo-fieldbook").stdout
        for topic in ("inline-seed", "block-seed", "fresh"):
            self.assertIn(f"knowledge/{topic}/content.md", graph)
        for topic in ("quoted", "reseed"):
            self.assertNotIn(f"knowledge/{topic}/content.md", graph)

    def test_doctor_distinguishes_an_expired_target_from_a_missing_target(self) -> None:
        self.note("aging", 0)
        pipeline = self.data / "pipelines/run-when-committing.md"
        initial_pipeline = pipeline.read_text(encoding="utf-8") + "\n[[knowledge/aging/content]]\n"
        write_text(pipeline, initial_pipeline)
        graph_path = self.data / ".state/repo-fieldbook-user-data-graph.md"

        self.doctor()
        self.assertIn("knowledge/aging/content.md", graph_path.read_text(encoding="utf-8"))

        self.note("aging", 8)
        self.doctor()
        graph = graph_path.read_text(encoding="utf-8")
        self.assertNotIn("knowledge/aging/content.md", graph)
        self.assertIn("- Links to omitted short-term items: 1", graph)
        self.assertIn("- Links unresolved: 0", graph)

        write_text(pipeline, initial_pipeline + "\n[[knowledge/missing/content]]\n")
        doctor = self.doctor(check=False)
        self.assertEqual(doctor.returncode, 3, doctor.stdout)
        report = (self.data / ".state/repo-fieldbook-doctor-report.md").read_text(encoding="utf-8")
        self.assertIn("Unresolved link [[knowledge/missing/content]]", report)
        self.assertNotIn("Unresolved link [[knowledge/aging/content]]", report)
