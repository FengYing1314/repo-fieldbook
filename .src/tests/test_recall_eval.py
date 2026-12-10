from __future__ import annotations

import hashlib
import json
import subprocess
import sys

from support import SCRIPTS_ROOT, RepoFieldbookTestCase, tree_snapshot, write_json, write_text


class RecallEvaluationTests(RepoFieldbookTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.note_path = ".repo-fieldbook/knowledge/river-flow-check/content.md"
        self.cases_path = self.case_root / "cases.json"
        write_text(
            self.project / self.note_path,
            "---\n"
            "id: river-flow-check\n"
            "type: knowledge\n"
            "title: RiverFlowCheck gate verification\n"
            "status: active\n"
            "created: 2026-02-28\n"
            "updated: 2026-02-28\n"
            "tags: [river, verification]\n"
            "---\n"
            "# RiverFlowCheck gate verification\n\n"
            "## Summary\n\n"
            "Inspect the flow meter before opening the gate.\n",
        )

    def evaluate(self, encoding: str | None = None) -> subprocess.CompletedProcess:
        environment = self.env()
        if encoding is not None:
            environment["PYTHONIOENCODING"] = encoding
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_ROOT / "evaluate-recall.py"),
                "--cwd",
                str(self.project),
                "--cases",
                str(self.cases_path),
                "--repeats",
                "2",
            ],
            cwd=str(self.case_root),
            env=environment,
            text=True,
            capture_output=True,
            timeout=20,
        )

    def test_measures_hits_and_empty_results_without_writing_project_files(self) -> None:
        write_json(
            self.cases_path,
            {
                "cases": [
                    {
                        "id": "命中",
                        "query": "RiverFlowCheck gate verification",
                        "relevant": [self.note_path],
                    },
                    {"id": "unrelated", "query": "quasar phosphorescent ultraviolet", "relevant": []},
                ],
            },
        )
        before = tree_snapshot(self.case_root)

        result = self.evaluate(encoding="ascii")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.isascii())
        self.assertEqual(tree_snapshot(self.case_root), before)
        report = json.loads(result.stdout)
        self.assertEqual(report["cases_sha256"], hashlib.sha256(self.cases_path.read_bytes()).hexdigest())
        note = (self.project / self.note_path).read_text(encoding="utf-8").encode("utf-8")
        corpus = json.dumps([[self.note_path, hashlib.sha256(note).hexdigest()]], separators=(",", ":"))
        self.assertEqual(report["corpus_sha256"], hashlib.sha256(corpus.encode("ascii")).hexdigest())
        self.assertEqual(report["counts"], {"cases": 2, "answerable": 1, "no_answer": 1})
        by_id = {case["id"]: case for case in report["cases"]}
        self.assertEqual(by_id["命中"]["relevant"], [self.note_path])
        self.assertEqual(by_id["unrelated"]["relevant"], [])
        for method in ("baseline", "ranked"):
            with self.subTest(method=method):
                summary = report["summary"][method]
                self.assertEqual(summary["hits"], 1)
                self.assertEqual(summary["all_relevant_hits"], 1)
                self.assertEqual(summary["hit_rate"], 1.0)
                self.assertEqual(summary["mrr"], 1.0)
                self.assertEqual(summary["correct_empty"], 1)
                self.assertEqual(summary["empty_accuracy"], 1.0)
                self.assertGreaterEqual(summary["median_query_ms"], 0.0)
                self.assertEqual(by_id["命中"][method]["paths"], [self.note_path])
                self.assertEqual(by_id["命中"][method]["first_hit_rank"], 1)
                self.assertEqual(by_id["unrelated"][method]["paths"], [])
                self.assertIsNone(by_id["unrelated"][method]["first_hit_rank"])

    def test_measures_partial_recall_and_penalizes_irrelevant_candidates(self) -> None:
        alternate = ".repo-fieldbook/knowledge/sluice-procedure/content.md"
        distractor = ".repo-fieldbook/knowledge/replica-inspection/content.md"
        write_text(self.project / alternate, "# Sluice procedure\n\nConfirm the depth marker.\n")
        write_text(
            self.project / distractor,
            "# Replica RiverFlowCheck gate verification\n\nCalibrate the demonstration model.\n",
        )
        write_json(
            self.cases_path,
            {
                "cases": [
                    {
                        "id": "partial",
                        "query": "RiverFlowCheck gate verification",
                        "relevant": [self.note_path, alternate],
                    },
                    {
                        "id": "unsupported",
                        "query": "RiverFlowCheck gate verification on LunarOutpost",
                        "relevant": [],
                    },
                ],
            },
        )

        result = self.evaluate()

        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        by_id = {case["id"]: case for case in report["cases"]}
        self.assertEqual(set(by_id["partial"]["baseline"]["paths"]), {self.note_path, distractor})
        self.assertTrue(by_id["unsupported"]["baseline"]["paths"])

        relevant = {self.note_path, alternate}
        for method in ("baseline", "ranked"):
            with self.subTest(method=method):
                partial = by_id["partial"][method]
                unsupported = by_id["unsupported"][method]
                partial_paths = partial["paths"]
                unsupported_paths = unsupported["paths"]
                matched = len(relevant.intersection(partial_paths))
                total_returned = len(partial_paths) + len(unsupported_paths)
                self.assertEqual(partial["returned"], len(partial_paths))
                self.assertEqual(unsupported["returned"], len(unsupported_paths))
                self.assertEqual(partial["relevant_returned"], matched)
                self.assertEqual(unsupported["relevant_returned"], 0)

                summary = report["summary"][method]
                self.assertEqual(summary["top1_hits"], int(bool(relevant.intersection(partial_paths[:1]))))
                self.assertEqual(summary["macro_recall"], matched / len(relevant))
                self.assertEqual(summary["all_relevant_hits"], int(matched == len(relevant)))
                self.assertEqual(summary["precision"], matched / total_returned if total_returned else None)
                self.assertEqual(summary["correct_empty"], int(not unsupported_paths))

    def test_rejects_relevance_paths_missing_from_the_corpus(self) -> None:
        missing = ".repo-fieldbook/knowledge/obsolete-check/content.md"
        write_json(
            self.cases_path,
            {"cases": [{"id": "stale", "query": "gate verification", "relevant": [missing]}]},
        )

        result = self.evaluate()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not present in the corpus", result.stderr)
        self.assertIn(missing, result.stderr)

    def test_returns_both_required_notes_for_a_complete_case(self) -> None:
        second = ".repo-fieldbook/knowledge/gate-close/content.md"
        write_text(self.project / second, "# RiverFlowCheck gate verification\n\nLog the closing depth.\n")
        write_json(self.cases_path, {
            "cases": [{"id": "full", "query": "RiverFlowCheck gate verification", "relevant": [self.note_path, second]}],
        })

        result = self.evaluate()

        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        for method in ("baseline", "ranked"):
            with self.subTest(method=method):
                self.assertEqual(set(report["cases"][0][method]["paths"]), {self.note_path, second})
                self.assertEqual(report["summary"][method]["all_relevant_hits"], 1)
                self.assertEqual(report["summary"][method]["macro_recall"], 1.0)

    def test_baseline_does_not_match_a_shared_data_directory_prefix(self) -> None:
        write_json(
            self.cases_path, {"cases": [{"id": "directory", "query": "RepoFieldbook", "relevant": []}]},
        )

        result = self.evaluate()

        self.assertEqual(result.returncode, 0, result.stderr)
        row = json.loads(result.stdout)["cases"][0]
        self.assertEqual(row["baseline"]["paths"], [])
        self.assertEqual(row["ranked"]["paths"], [])
