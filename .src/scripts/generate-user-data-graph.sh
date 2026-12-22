#!/bin/bash
# Generate Mermaid graph markdown for the current RepoFieldbook user data root.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"

usage() {
    cat <<'USAGE'
Usage:
  generate-user-data-graph.sh [--root <path>] [--output <path>]

Options:
  --root <path>      Scan root. Default: current user data root
  --output <path>    Output markdown file. Default: stdout
  --print-graph      Also send the generated Markdown to stdout when saving a file
  -h, --help         Show this help
USAGE
}

ROOT=""
OUTPUT="-"
PRINT_GRAPH=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --print-graph)
            PRINT_GRAPH=1
            shift
            ;;
        --root)
            [[ $# -ge 2 ]] || { echo "Missing value for --root" >&2; exit 1; }
            ROOT="$2"
            shift 2
            ;;
        --output)
            [[ $# -ge 2 ]] || { echo "Missing value for --output" >&2; exit 1; }
            OUTPUT="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown argument: $1" >&2
            usage
            exit 1
            ;;
    esac
done

PROJECT_ROOT="$(project_root)"
if [[ -z "$ROOT" ]]; then
    ROOT="$(user_data_root)"
fi
ROOT="$(to_posix_path "$ROOT")"

if [[ ! -d "$ROOT" ]]; then
    echo "Scan root does not exist: $ROOT" >&2
    exit 1
fi

if [[ "$OUTPUT" != "-" ]]; then
    OUTPUT="$(to_posix_path "$OUTPUT")"
    if [[ "$OUTPUT" != /* ]]; then
        OUTPUT="$PROJECT_ROOT/$OUTPUT"
    fi
fi

ensure_python_env
exec "$PYTHON_BIN" -B - "$ROOT" "$OUTPUT" "$SCRIPT_DIR/../core" "$PRINT_GRAPH" <<'PY'
import os
import posixpath
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, sys.argv[3])
from hook_runtime import write_text_atomic_if_changed
from note_metadata import CATEGORIES, note_paths

root = Path(sys.argv[1]).absolute()
output = Path(sys.argv[2]).absolute() if sys.argv[2] != "-" else None

members = defaultdict(list)
aliases = defaultdict(set)
ids = {}
links = []


for path in note_paths(root):
    if path == output:
        continue
    rel = path.relative_to(root).as_posix()
    logical = rel[len("short-term/"):] if rel.startswith("short-term/") else rel
    members[logical.split("/", 1)[0]].append(rel)
    ids[rel] = f"n{len(ids) + 1}"
    # 不带层级的引用只有在两层合起来唯一时才能确定目标。
    for alias in (rel[:-3], logical[:-3], path.stem):
        aliases[alias].add(rel)
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            label = ""
            for keyword, chinese in (("based-on", "基于"), ("leads-to", "导致"), ("related", "相关")):
                if keyword in line.lower() or chinese in line:
                    label = keyword
                    break
            for raw in re.findall(r"\[\[([^\[\]]+)\]\]", line):
                token = raw.split("|", 1)[0].split("#", 1)[0].strip()
                if token:
                    links.append((rel, label, token))


def resolve(source, token):
    key = token[:-3] if token.endswith(".md") else token
    if key.startswith(("./", "../")):
        target = posixpath.normpath(posixpath.join(posixpath.dirname(source), key + ".md"))
        return target if target in ids else None
    if key.startswith("/"):
        target = key[1:] + ".md"
        return target if target in ids else None
    targets = aliases.get(key, ())
    return next(iter(targets)) if len(targets) == 1 else None


lines = ["<!-- AUTO-GENERATED FILE. DO NOT EDIT MANUALLY. -->", "",
         "# RepoFieldbook User Data Graph", "", "```mermaid", "graph LR"]
for category in CATEGORIES:
    if not members[category]:
        continue
    lines.append(f'  subgraph "{category.title()}"')
    for rel in members[category]:
        label = rel.replace('"', "#quot;").replace("\n", " ").replace("\r", " ")
        lines.append(f'    {ids[rel]}["{label}"]')
    lines.append("  end")

edges = set()
unresolved = set()
for src, label, token in links:
    target = resolve(src, token)
    if target:
        edges.add((src, label, target))
    else:
        unresolved.add((src, token))

resolved = 0
for src, label, target in sorted(edges):
    if label == "leads-to" and (target, "based-on", src) in edges:
        continue
    annotation = f"|{label}|" if label else ""
    lines.append(f"  {ids[src]} -->{annotation} {ids[target]}")
    resolved += 1

lines.extend(["```", "", "### Summary", "", f"- Notes scanned: {len(ids)}",
              f"- Links found: {len(links)}", f"- Links resolved: {resolved}",
              f"- Links unresolved: {len(unresolved)}"])
if unresolved:
    lines.extend(["", "### Unresolved Links", ""])
    for src, token in sorted(unresolved):
        lines.append(f"- `{src}` -> `[[{token}]]`")

text = "\n".join(lines) + "\n"
if output is not None:
    if output.is_symlink():
        sys.exit(f"Refused redirected graph output: {output}")
    os.umask(0o077)
    write_text_atomic_if_changed(output, text)
if sys.argv[4] == "1":
    sys.stdout.buffer.write(text.encode("utf-8"))
elif output is None:
    sys.stdout.write(text)
else:
    print(f"✅ Graph generated: {output}")
PY
