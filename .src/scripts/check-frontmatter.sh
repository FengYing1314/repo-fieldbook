#!/bin/bash
# Quick frontmatter + structural validator for RepoFieldbook user data root.
# No external dependency; uses Python stdlib only.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"

ROOT=""
FORMAT="text"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --root)
      [[ $# -ge 2 ]] || { echo "Missing value for --root" >&2; exit 1; }
      ROOT="$2"
      shift 2
      ;;
    --format)
      [[ $# -ge 2 ]] || { echo "Missing value for --format" >&2; exit 1; }
      FORMAT="$2"
      shift 2
      ;;
    -h|--help)
      cat <<'USAGE'
Usage:
  check-frontmatter.sh [--root <path>] [--format <text|json>]

Options:
  --root <path>      Scan root. Default: current user data root
  --format <fmt>     Output format: text | json. Default: text
  -h, --help         Show help
USAGE
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      exit 1
      ;;
  esac
done

case "$FORMAT" in
  text|json)
    ;;
  *)
    echo "Unsupported --format: $FORMAT (expected: text|json)" >&2
    exit 1
    ;;
esac

if [[ -z "$ROOT" ]]; then
  ROOT="$(user_data_root)"
fi
ROOT="$(to_posix_path "$ROOT")"

ensure_python_env
[[ -n "${PYTHON_BIN:-}" ]] || { echo "Python not found" >&2; exit 1; }

"$PYTHON_BIN" - "$ROOT" "$FORMAT" "$SCRIPT_DIR/../core" <<'PY'
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, sys.argv[3])
from note_metadata import note_paths, parse_date, parse_frontmatter

root = Path(sys.argv[1])
fmt = sys.argv[2]

allowed_types = {"maxim", "decision", "knowledge", "pipeline"}
allowed_status = {"draft", "active", "archived"}
required_keys = ["id", "type", "title", "status", "created", "updated", "tags"]
id_re = re.compile(r"^[a-z0-9][a-z0-9-]*$")
pipeline_name_re = re.compile(
    r"run-when-[a-z0-9-]+(?:\.migrated\.\d{8}T\d{6}Z\.[a-f0-9]{10}(?:\.\d+)?)?\.md"
)


@dataclass
class Issue:
    level: str  # MUST_FIX / SHOULD_FIX
    code: str
    path: str
    message: str


issues: list[Issue] = []
files = list(note_paths(root))

if not root.exists():
    issues.append(Issue("MUST_FIX", "FM-000", str(root), "User data root does not exist"))

for p in files:
    rel = str(p.relative_to(root))
    # Strip short-term/ prefix for validation so rules match the target layer
    check_rel = rel[len("short-term/"):] if rel.startswith("short-term/") else rel

    if check_rel == "maxims/custom.md":  # 已有项目的手写索引没有条目元数据。
        continue
    if check_rel.startswith("pipelines/") and not pipeline_name_re.fullmatch(p.name):
        issues.append(Issue("MUST_FIX", "FM-302", rel, "Use run-when-<scenario>.md for a pipeline"))

    text = p.read_text(encoding="utf-8", errors="replace")
    fm, parse_errors, fm_state = parse_frontmatter(text.splitlines())

    if fm is None:
        if fm_state == "unclosed":
            issues.append(Issue("MUST_FIX", "FM-101", rel, "Frontmatter opening found but not closed (missing closing ---)"))
        else:
            issues.append(Issue("MUST_FIX", "FM-102", rel, "Missing frontmatter (must add unified top-level metadata)"))
        continue

    for err in parse_errors:
        issues.append(Issue("MUST_FIX", "FM-103", rel, f"Frontmatter syntax error: {err}"))

    missing = [k for k in required_keys if k not in fm]
    if missing:
        issues.append(Issue("MUST_FIX", "FM-104", rel, f"Missing required fields: {', '.join(missing)}"))

    v_type = fm.get("type")
    if isinstance(v_type, str) and v_type and v_type not in allowed_types:
        issues.append(Issue("MUST_FIX", "FM-201", rel, f"Invalid type: {v_type} (allowed: {', '.join(sorted(allowed_types))})"))

    v_status = fm.get("status")
    if isinstance(v_status, str) and v_status and v_status not in allowed_status:
        issues.append(Issue("MUST_FIX", "FM-202", rel, f"Invalid status: {v_status} (allowed: {', '.join(sorted(allowed_status))})"))

    v_id = fm.get("id")
    if isinstance(v_id, str) and v_id and not id_re.match(v_id):
        issues.append(Issue("MUST_FIX", "FM-203", rel, "Invalid id (only lowercase letters, digits, and hyphens allowed; must not start with a hyphen)"))

    for key in ["created", "updated"]:
        v = fm.get(key)
        if isinstance(v, str) and v and parse_date(v) is None:
            issues.append(Issue("MUST_FIX", "FM-204", rel, f"Invalid {key} (must be YYYY-MM-DD)"))

    v_tags = fm.get("tags")
    if v_tags is not None and not isinstance(v_tags, list):
        issues.append(Issue("MUST_FIX", "FM-205", rel, "Invalid tags (must be an array, e.g. [repo-fieldbook, maxim])"))

must_fix = [x for x in issues if x.level == "MUST_FIX"]
should_fix = [x for x in issues if x.level == "SHOULD_FIX"]

if fmt == "json":
    out = {
        "root": str(root),
        "files_scanned": len(files),
        "summary": {
            "must_fix_count": len(must_fix),
            "should_fix_count": len(should_fix),
            "total_issues": len(issues),
        },
        "issues": [
            {
                "level": i.level,
                "code": i.code,
                "path": i.path,
                "message": i.message,
            }
            for i in issues
        ],
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
else:
    print("# Frontmatter Check Report")
    print()
    print(f"- Root: `{root}`")
    print(f"- Files scanned: {len(files)}")
    print(f"- MUST_FIX: {len(must_fix)}")
    print(f"- SHOULD_FIX: {len(should_fix)}")
    print()

    print("## MUST_FIX")
    if not must_fix:
        print("- (none)")
    else:
        for i in must_fix:
            print(f"- [{i.code}] `{i.path}`: {i.message}")
    print()

    print("## SHOULD_FIX")
    if not should_fix:
        print("- (none)")
    else:
        for i in should_fix:
            print(f"- [{i.code}] `{i.path}`: {i.message}")
PY
