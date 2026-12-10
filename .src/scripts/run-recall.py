#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))

from recall_runtime import load_entries, rank_entries  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Find relevant RepoFieldbook memory without writing project state.")
    parser.add_argument("--cwd", type=Path, default=Path.cwd(), help="Project directory or a directory inside it.")
    parser.add_argument("--project-root", type=Path, help="Require this project before reading any notes.")
    parser.add_argument("--data-root", type=Path, help="Use this data directory inside the explicit project root.")
    parser.add_argument("--query", required=True, help="Task description, file path, or code symbol.")
    parser.add_argument("--limit", type=int, choices=range(1, 6), default=3)
    args = parser.parse_args()
    if not args.query.strip():
        parser.error("--query must contain text.")
    try:
        project, data, entries = load_entries(args.cwd, project_root=args.project_root, data_root=args.data_root)
        candidates = rank_entries(entries, args.query, args.limit)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({
        "project_root": str(project) if project else None,
        "data_root": str(data) if data else None,
        "candidates": candidates,
    }))


if __name__ == "__main__":
    main()
