#!/bin/bash
# Structural checks used by RepoFieldbook Doctor.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"

usage() {
  cat <<'USAGE'
Usage:
  scan-structure.sh [--root <path>] [--output <path>] [--format <json|text>] [--require-integration] [--fail-on-drift]

Options:
  --root <path>       Scan root. Default: current user data root
  --output <path>     Output file path. Default: stdout
  --format <fmt>      Output format: json | text. Default: json
  --fail-on-drift     Exit with code 3 when MUST_FIX findings exist
  --require-integration  Promote AGENTS.md integration findings to MUST_FIX
  -h, --help          Show help
USAGE
}

ROOT=""
OUTPUT="-"
FORMAT="json"
FAIL_ON_DRIFT=0
REQUIRE_INTEGRATION=0

while [[ $# -gt 0 ]]; do
  case "$1" in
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
    --format)
      [[ $# -ge 2 ]] || { echo "Missing value for --format" >&2; exit 1; }
      FORMAT="$2"
      shift 2
      ;;
    --fail-on-drift)
      FAIL_ON_DRIFT=1
      shift
      ;;
    --require-integration)
      REQUIRE_INTEGRATION=1
      shift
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

case "$FORMAT" in
  json|text)
    ;;
  *)
    echo "Unsupported --format: $FORMAT (expected: json|text)" >&2
    exit 1
    ;;
esac

PROJECT_ROOT="$(project_root)" || exit 1
PROJECT_ROOT="$(to_posix_path "$PROJECT_ROOT")"
if [[ -z "$ROOT" ]]; then
  ROOT="$(user_data_root)"
fi
ROOT="$(to_posix_path "$ROOT")"
if [[ "$OUTPUT" != "-" ]]; then
  OUTPUT="$(to_posix_path "$OUTPUT")"
  if [[ "$OUTPUT" != /* ]]; then
    OUTPUT="$PROJECT_ROOT/$OUTPUT"
  fi
  mkdir -p "$(dirname "$OUTPUT")"
fi

SKILL_ROOT="$(skill_root_from_script "$SCRIPT_DIR")"
SCHEMA_FILE="$SKILL_ROOT/.src/core/schema.json"
TIMESTAMP="$(runtime_now_utc)"

ensure_python_env
[[ -n "${PYTHON_BIN:-}" ]] || { echo "Python not found" >&2; exit 1; }

"$PYTHON_BIN" - "$ROOT" "$PROJECT_ROOT" "$SKILL_ROOT" "$SCHEMA_FILE" "$FORMAT" "$OUTPUT" "$TIMESTAMP" "$FAIL_ON_DRIFT" "$REQUIRE_INTEGRATION" <<'PY'
from __future__ import annotations

import importlib.util
import json
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Finding:
    finding_id: str
    severity: str
    category: str
    path: str
    message: str
    recommended_action: str

    def as_dict(self) -> dict[str, str]:
        return {
            "id": self.finding_id,
            "severity": self.severity,
            "category": self.category,
            "path": self.path,
            "message": self.message,
            "recommended_action": self.recommended_action,
        }


root = Path(sys.argv[1])
project_root = Path(sys.argv[2])
skill_root = Path(sys.argv[3])
schema_file = Path(sys.argv[4])
fmt = sys.argv[5]
output = sys.argv[6]
generated_at = sys.argv[7]
fail_on_drift = sys.argv[8] == "1"
require_integration = sys.argv[9] == "1"

sys.path.insert(0, str(skill_root / ".src" / "core"))
from hook_runtime import write_text_atomic_if_changed

findings: list[Finding] = []
dedupe_keys: set[tuple[str, str, str]] = set()

core_file = skill_root / ".src" / "core" / "repo_fieldbook_core.py"
spec = importlib.util.spec_from_file_location("repo_fieldbook_core", core_file)
if spec is None or spec.loader is None:
    raise SystemExit(f"failed to load core module: {core_file}")
core_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core_module)
try:
    schema = core_module.load_schema(schema_file)
except Exception as exc:  # noqa: BLE001
    raise SystemExit(f"failed to load schema: {exc}") from exc

required_dirs = [str(x) for x in schema.get("required_dirs", [])]
optional_dirs = [str(x) for x in schema.get("optional_dirs", [])]
critical_files = []
for item in schema.get("critical_files", []):
    if not isinstance(item, dict):
        continue
    target = item.get("target")
    template = item.get("template")
    if not isinstance(target, str) or not isinstance(template, str):
        continue
    critical_files.append((root / target, skill_root / template))

skill_file = skill_root / "skills" / "repo-fieldbook" / "SKILL.md"
instructions_cfg = schema.get("instructions") if isinstance(schema.get("instructions"), dict) else {}
instruction_start_marker = str(instructions_cfg.get("start_marker", "<!-- repo-fieldbook:instructions:start -->"))
instruction_end_marker = str(instructions_cfg.get("end_marker", "<!-- repo-fieldbook:instructions:end -->"))
integration_severity = "MUST_FIX" if require_integration else "SHOULD_FIX"



def add_finding(
    finding_id: str,
    severity: str,
    category: str,
    path: Path | str,
    message: str,
    recommended_action: str,
) -> None:
    path_str = str(path)
    key = (finding_id, severity, path_str)
    if key in dedupe_keys:
        return
    dedupe_keys.add(key)
    findings.append(
        Finding(
            finding_id=finding_id,
            severity=severity,
            category=category,
            path=path_str,
            message=message,
            recommended_action=recommended_action,
        )
    )


def read_text_normalized(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")


if not root.exists():
    add_finding(
        "STR-001", "MUST_FIX", "missing_root", root,
        "User data root directory does not exist.",
        "Run init to initialize the RepoFieldbook project in this repository.",
    )

if not skill_file.is_file():
    add_finding(
        "STR-003", "MUST_FIX", "missing_skill_file", skill_file,
        "Codex plugin skill is missing.",
        "Ensure the RepoFieldbook plugin installation contains skills/repo-fieldbook/SKILL.md.",
    )
elif core_module.load_skill_description(skill_file) is None:
    add_finding(
        "STR-901", "MUST_FIX", "scanner_template_missing", skill_file,
        "Plugin skill description is missing or invalid.",
        "Fix the plugin installation or update to a complete version, then retry.",
    )

state_file = root / "state.md"
if root.exists() and not state_file.is_file():
    add_finding(
        "STR-004", "MUST_FIX", "missing_state_file", state_file,
        "Project state.md does not exist.",
        "Run init to generate state.md in the active data root.",
    )

for d in required_dirs:
    p = root / d
    if not p.is_dir():
        add_finding(
            "STR-002", "MUST_FIX", "missing_directory", p,
            f"Missing required directory: {d}/",
            "Run init to restore the directory structure, then re-run doctor.",
        )

for d in optional_dirs:
    p = root / d
    if not p.is_dir():
        add_finding(
            "STR-003", "INFO", "missing_optional_directory", p,
            f"Optional directory not found: {d}/",
            "Run init if the project needs this optional directory.",
        )

for target, template in critical_files:
    if not target.is_file():
        add_finding(
            "STR-201", "SHOULD_FIX", "missing_seed_file", target,
            "Default seed file is missing.",
            "Run init to add missing defaults and preserve customized files.",
        )
        continue
    if not template.is_file():
        add_finding(
            "STR-901", "MUST_FIX", "scanner_template_missing", template,
            "Template required for scanning is missing, cannot complete verification: Critical file template missing, cannot verify critical file alignment",
            "Fix the skill installation or update to a complete version, then retry.",
        )
        continue
    # Seed files become project-owned after creation. Customized content is not
    # drift and must never be graded as damage.

def scan_instruction_file(expected_routes: list[str]) -> Path | None:
    try:
        target = core_module.project_instruction_file(project_root)
        readable_target = target.resolve()
        readable_target.relative_to(project_root.resolve())
    except (OSError, ValueError, RuntimeError) as exc:
        add_finding(
            "STR-704", integration_severity, "unsafe_instruction_path", project_root,
            f"Cannot inspect the active Codex instruction file: {exc}",
            "Verify the Codex instruction path before checking or synchronizing its routing block.",
        )
        return None

    if not readable_target.is_file():
        add_finding(
            "STR-701", integration_severity, "missing_instruction_file", target,
            f"{target.name} is missing the RepoFieldbook short routing block.",
            f"Run sync-instructions to add the RepoFieldbook How To Use block to {target.name}.",
        )
        return target

    block = None
    try:
        raw_instructions = readable_target.read_bytes()
        span = core_module.managed_block_span(raw_instructions, instruction_start_marker, instruction_end_marker)
        if span is not None:
            block = raw_instructions[span[0]:span[1]].decode("utf-8").replace("\r\n", "\n").rstrip("\n")
    except (OSError, ValueError):
        pass
    if block is None:
        add_finding(
            "STR-702", integration_severity, "instruction_block_malformed", target,
            f"{target.name} is missing a valid RepoFieldbook routing marker block.",
            "Run sync-instructions to insert a valid block. Fix duplicated or unpaired markers first.",
        )
    else:
        expected_block = core_module.instruction_block(
            expected_routes, instruction_start_marker, instruction_end_marker,
        ).rstrip("\n")
        if block != expected_block:
            add_finding(
                "STR-703", integration_severity, "instruction_content_drift", target,
                f"The {target.name} routing block differs from current pipeline routes.",
                "Run sync-instructions to refresh the block from current pipeline routes.",
            )
    return target


expected_routes = core_module.instruction_routes(root, project_root)
instruction_file = scan_instruction_file(expected_routes) if root.exists() and expected_routes else None

# Check for inline graph in state.md (should be a reference pointer, not full content).
if state_file.is_file():
    state_text = read_text_normalized(state_file)
    if "```mermaid" in state_text:
        add_finding(
            "STR-601", "SHOULD_FIX", "state_inline_graph", state_file,
            "state.md contains inline mermaid graph. Graph should be a reference to .state/repo-fieldbook-user-data-graph.md.",
            "Run doctor to regenerate state.md with a graph reference.",
        )

must_fix = sum(1 for f in findings if f.severity == "MUST_FIX")
should_fix = sum(1 for f in findings if f.severity == "SHOULD_FIX")
status = "aligned" if must_fix == 0 else "drift"
state = core_module.classify_state(
    has_missing_root=any(f.finding_id == "STR-001" for f in findings),
    has_missing_directories=any(f.finding_id == "STR-002" for f in findings),
    has_missing_critical_files=any(f.finding_id == "STR-201" for f in findings),
    must_fix_count=must_fix,
)

flags = {
    "has_missing_root": any(f.finding_id == "STR-001" for f in findings),
    "has_missing_directories": any(f.finding_id == "STR-002" for f in findings),
    "has_missing_critical_files": any(f.finding_id == "STR-201" for f in findings),
    "has_critical_file_drift": any(f.finding_id == "STR-202" for f in findings),
    "has_state_inline_graph": any(f.finding_id == "STR-601" for f in findings),
    "has_missing_instruction_file": any(f.finding_id == "STR-701" for f in findings),
    "has_instruction_block_malformed": any(f.finding_id == "STR-702" for f in findings),
    "has_instruction_content_drift": any(f.finding_id == "STR-703" for f in findings),
    "has_unsafe_instruction_path": any(f.finding_id == "STR-704" for f in findings),
}

report = {
    "generated_at_utc": generated_at,
    "status": status,
    "state": state,
    "root": str(root),
    "project_root": str(project_root),
    "skill_root": str(skill_root),
    "client": "codex",
    "instruction_file": instruction_file.name if instruction_file is not None else "",
    "require_integration": require_integration,
    "summary": {
        "must_fix_count": must_fix,
        "should_fix_count": should_fix,
        "total_findings": len(findings),
    },
    "flags": flags,
    "findings": [f.as_dict() for f in findings],
}


def render_text(data: dict) -> str:
    lines: list[str] = []
    lines.append("# RepoFieldbook Structure Scan")
    lines.append("")
    lines.append(f"- status: `{data['status']}`")
    lines.append(f"- generated_at_utc: `{data['generated_at_utc']}`")
    lines.append(f"- root: `{data['root']}`")
    lines.append(f"- must_fix: `{data['summary']['must_fix_count']}`")
    lines.append(f"- should_fix: `{data['summary']['should_fix_count']}`")
    lines.append("")
    lines.append("## Findings")
    if not data["findings"]:
        lines.append("- none")
        return "\n".join(lines) + "\n"
    for item in data["findings"]:
        lines.append(
            f"- [{item['severity']}] {item['id']} | {item['category']} | `{item['path']}` | {item['message']}"
        )
    return "\n".join(lines) + "\n"


if fmt == "json":
    out = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
else:
    out = render_text(report)

if output == "-":
    sys.stdout.write(out)
else:
    write_text_atomic_if_changed(Path(output), out)

if fail_on_drift and must_fix > 0:
    sys.exit(3)
PY
