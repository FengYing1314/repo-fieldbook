#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from time import perf_counter


# 评测只读取项目原文，运行时也不在安装目录生成字节码缓存。
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))

from recall_runtime import RecallEntry, load_entries, query_terms, rank_entries  # noqa: E402


@dataclass(frozen=True)
class Case:
    id: str
    query: str
    relevant: list[str]


def parse_cases(content: bytes, entry_paths: set[str]) -> list[Case]:
    document = json.loads(content)
    if not isinstance(document, dict) or not isinstance(document.get("cases"), list) or not document["cases"]:
        raise ValueError("Expected a JSON object with a nonempty cases array.")

    cases = []
    seen_ids = set()
    for position, raw in enumerate(document["cases"], start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"Case {position} must be an object.")
        identifier, query, relevant = (raw.get(key) for key in ("id", "query", "relevant"))
        if not isinstance(identifier, str) or not identifier.strip():
            raise ValueError(f"Case {position} needs a nonempty string id.")
        identifier = identifier.strip()
        if identifier in seen_ids:
            raise ValueError(f"Duplicate case id: {identifier}")
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"Case {identifier} needs a nonempty string query.")
        if not isinstance(relevant, list) or any(not isinstance(item, str) for item in relevant):
            raise ValueError(f"Case {identifier} needs a relevant array of project-relative paths.")
        if len(relevant) != len(set(relevant)):
            raise ValueError(f"Case {identifier} has duplicate relevant paths.")
        missing = sorted(set(relevant) - entry_paths)
        if missing:
            raise ValueError(f"Case {identifier} references memory not present in the corpus: {', '.join(missing)}")
        seen_ids.add(identifier)
        cases.append(Case(identifier, query.strip(), relevant))
    return cases


def keyword_paths(records: list[tuple[str, set[str]]], query: str, limit: int) -> list[str]:
    """对整条笔记做无字段权重的关键词匹配，用原文路径打破并列。"""
    terms = query_terms(query)
    scores = [(len(terms & record_terms), path) for path, record_terms in records]
    scores.sort(key=lambda item: (-item[0], item[1]))
    return [path for score, path in scores[:limit] if score]


def corpus_sha256(entries: list[RecallEntry]) -> str:
    records = [
        [entry.path, hashlib.sha256(entry.text.encode("utf-8")).hexdigest()]
        for entry in sorted(entries, key=lambda item: item.path)
    ]
    canonical_json = json.dumps(records, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(canonical_json.encode("ascii")).hexdigest()


def evaluate(
    cwd: Path, cases_path: Path, limit: int, repeats: int, *,
    project: Path | None = None, data: Path | None = None,
) -> dict:
    started = perf_counter()
    project_root, data_root, entries = load_entries(cwd, project_root=project, data_root=data)
    shared_load_ms = (perf_counter() - started) * 1000
    if project_root is None:
        raise ValueError(f"No RepoFieldbook project found from {cwd}.")
    cases_content = cases_path.read_bytes()
    cases = parse_cases(cases_content, {entry.path for entry in entries})

    started = perf_counter()
    baseline = [
        (entry.path, query_terms(f"{entry.data_path}\n{entry.title}\n{entry.text}"))
        for entry in entries
    ]
    baseline_preparation_ms = (perf_counter() - started) * 1000
    methods = {
        "baseline": lambda query: keyword_paths(baseline, query, limit),
        "ranked": lambda query: [item["path"] for item in rank_entries(entries, query, limit)],
    }

    timings = {name: [] for name in methods}
    results = []
    for case_index, case in enumerate(cases):
        paths_by_method = {}
        case_times = {name: [] for name in methods}
        for repeat in range(repeats):
            # 交替执行顺序，减少热缓存对某一方法的固定偏差。
            order = ("baseline", "ranked") if (case_index + repeat) % 2 == 0 else ("ranked", "baseline")
            for name in order:
                started = perf_counter()
                paths_by_method[name] = methods[name](case.query)
                elapsed_ms = (perf_counter() - started) * 1000
                case_times[name].append(elapsed_ms)
                timings[name].append(elapsed_ms)

        row = {"id": case.id, "relevant": case.relevant}
        relevant = set(case.relevant)
        for name in methods:
            paths = paths_by_method[name]
            first_hit = next((index for index, path in enumerate(paths, start=1) if path in relevant), None)
            row[name] = {
                "paths": paths,
                "returned": len(paths),
                "relevant_returned": len(relevant.intersection(paths)),
                "first_hit_rank": first_hit,
                "median_query_ms": round(median(case_times[name]), 3),
            }
        results.append(row)

    answerable_rows = [row for row in results if row["relevant"]]
    answerable = len(answerable_rows)
    no_answer = len(results) - answerable
    summary = {}
    for name in methods:
        hit_ranks = [row[name]["first_hit_rank"] for row in results if row[name]["first_hit_rank"] is not None]
        correct_empty = sum(not row["relevant"] and not row[name]["returned"] for row in results)
        total_returned = sum(row[name]["returned"] for row in results)
        total_relevant = sum(row[name]["relevant_returned"] for row in results)
        recall_sum = sum(row[name]["relevant_returned"] / len(row["relevant"]) for row in answerable_rows)
        summary[name] = {
            "hits": len(hit_ranks),
            "top1_hits": hit_ranks.count(1),
            "all_relevant_hits": sum(row[name]["relevant_returned"] == len(row["relevant"]) for row in answerable_rows),
            "hit_rate": len(hit_ranks) / answerable if answerable else None,
            "mrr": sum(1 / rank for rank in hit_ranks) / answerable if answerable else None,
            "macro_recall": recall_sum / answerable if answerable else None,
            "precision": total_relevant / total_returned if total_returned else None,
            "correct_empty": correct_empty,
            "empty_accuracy": correct_empty / no_answer if no_answer else None,
            "median_query_ms": round(median(timings[name]), 3),
        }
    return {
        "project_root": str(project_root),
        "data_root": str(data_root),
        "entry_count": len(entries),
        "corpus_sha256": corpus_sha256(entries),
        "cases_sha256": hashlib.sha256(cases_content).hexdigest(),
        "limit": limit,
        "repeats": repeats,
        "shared_load_ms": round(shared_load_ms, 3),
        "baseline_preparation_ms": round(baseline_preparation_ms, 3),
        "timing_scope": {
            "shared_load_ms": "Read the corpus and prepare the ranked field tokens.",
            "baseline_preparation_ms": "Prepare whole-record keyword sets after loading.",
            "median_query_ms": (
                "Measure each in-memory implementation on the preloaded corpus, including ranked match metadata. "
                "Exclude corpus preparation, CLI startup, and agent execution."
            ),
        },
        "counts": {"cases": len(results), "answerable": answerable, "no_answer": no_answer},
        "summary": summary,
        "cases": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare RepoFieldbook recall against unweighted keyword matching.")
    parser.add_argument("--cwd", type=Path, default=Path.cwd(), help="Directory inside the project to evaluate.")
    parser.add_argument("--project-root", type=Path, help="Require this project before reading any notes.")
    parser.add_argument("--data-root", type=Path, help="Use this data directory inside the explicit project root.")
    parser.add_argument("--cases", type=Path, required=True, help="JSON file containing query cases and relevant paths.")
    parser.add_argument("--limit", type=int, choices=range(1, 6), default=3, help="Maximum candidates per query.")
    parser.add_argument("--repeats", type=int, default=10, help="Number of timed rankings per case and method.")
    options = parser.parse_args()
    if options.repeats < 1:
        parser.error("--repeats must be positive.")
    try:
        result = evaluate(
            options.cwd, options.cases, options.limit, options.repeats,
            project=options.project_root, data=options.data_root,
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
