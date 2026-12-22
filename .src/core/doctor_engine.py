from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hook_runtime import acquire_file_lock, write_json_atomic_if_changed, write_text_atomic_if_changed
from note_metadata import short_term_cutoff, short_term_dates


def _load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"Failed to parse json: {path} ({exc})")
    if not isinstance(data, dict):
        raise SystemExit(f"Invalid json root type: {path}")
    return data


def _requires_link(source: str) -> bool:
    return source.startswith(("decisions/", "pipelines/", "short-term/decisions/", "short-term/pipelines/"))


def _parse_graph(text: str) -> tuple[dict[str, int], list[tuple[str, str]]]:
    stats = {
        "notes": 0,
        "links": 0,
        "resolved": 0,
        "unresolved": 0,
    }

    patterns = {
        "notes": re.compile(r"^- Notes scanned:\s*(\d+)\s*$", flags=re.MULTILINE),
        "links": re.compile(r"^- Links found:\s*(\d+)\s*$", flags=re.MULTILINE),
        "resolved": re.compile(r"^- Links resolved:\s*(\d+)\s*$", flags=re.MULTILINE),
        "unresolved": re.compile(r"^- Links unresolved:\s*(\d+)\s*$", flags=re.MULTILINE),
    }
    for key, pat in patterns.items():
        m = pat.search(text)
        if not m:
            raise ValueError(f"Missing graph statistic: {key}")
        stats[key] = int(m.group(1))

    unresolved: list[tuple[str, str]] = []
    for m in re.finditer(r"^- `([^`]+)` -> `\[\[([^\]]+)\]\]`\s*$", text, flags=re.MULTILINE):
        unresolved.append((m.group(1), m.group(2)))

    return stats, unresolved


@dataclass
class Finding:
    finding_id: str
    severity: str
    category: str
    path: str
    rule_source: str
    message: str
    recommendation: str


def _yes_no(v: object) -> str:
    return "yes" if bool(v) else "no"


def _next_step(findings: list[Finding], schema: dict[str, Any]) -> str:
    doctor_cfg = schema.get("doctor") if isinstance(schema.get("doctor"), dict) else {}
    next_cfg = doctor_cfg.get("next_step") if isinstance(doctor_cfg.get("next_step"), dict) else {}
    categories = {finding.category for finding in findings}
    if categories.intersection(next_cfg.get("init_categories", [])):
        return "init"
    if categories.intersection(next_cfg.get("sync_instructions_categories", [])):
        return "sync-instructions"
    return "none"


def _build_report(
    *,
    status: str,
    next_step: str,
    check_time: str,
    project_root: str,
    user_root: str,
    graph_file: Path,
    graph_stats: dict[str, int],
    unresolved_links: list[tuple[str, str]],
    findings: list[Finding],
    must_fix: list[Finding],
    should_fix: list[Finding],
    info: list[Finding],
    flags: dict[str, Any],
    client: str,
    instruction_file: str,
    require_integration: bool,
) -> str:
    if graph_stats["unresolved"] == 0:
        graph_observation = "No broken graph links."
    else:
        hard = sum(1 for src, _ in unresolved_links if _requires_link(src))
        graph_observation = f"{graph_stats['unresolved']} unresolved links ({hard} decision/pipeline broken links)."

    lines: list[str] = []
    lines.append("# RepoFieldbook Doctor Report")
    lines.append("")
    lines.append("## 0) Header")
    lines.append(f"- Check time: {check_time}")
    lines.append(f"- Project root: `{project_root}`")
    lines.append(f"- Data root: `{user_root}`")
    lines.append(f"- Client integration: `{client}` ({'required' if require_integration else 'advisory'})")
    lines.append("")
    lines.append("## 1) Executive Summary")
    lines.append(f"- Overall status: {status}")
    lines.append(f"- MUST_FIX: {len(must_fix)}")
    lines.append(f"- SHOULD_FIX: {len(should_fix)}")
    lines.append(f"- INFO: {len(info)}")
    lines.append(f"- Suggested next step: `{next_step}`")
    lines.append("")
    lines.append("## 1.5) Graph Summary")
    lines.append(f"- Graph file: `{graph_file}`")
    lines.append(f"- Notes scanned: {graph_stats['notes']}")
    lines.append(f"- Links found: {graph_stats['links']}")
    lines.append(f"- Links resolved: {graph_stats['resolved']}")
    lines.append(f"- Links unresolved: {graph_stats['unresolved']}")
    lines.append(f"- Observation: {graph_observation}")
    lines.append("")
    lines.append("## 2) Must Fix (by priority)")
    if not must_fix:
        lines.append("- (none)")
    else:
        for i, f in enumerate(must_fix, start=1):
            lines.append(f"{i}. [{f.finding_id}] {f.message}")
            lines.append(f"   File: `{f.path}`")
            lines.append(f"   Rule: `{f.rule_source}`")
            lines.append(f"   Fix: {f.recommendation}")
            lines.append("")
    if lines and lines[-1] == "":
        lines.pop()
    lines.append("")
    lines.append("## 3) Should Fix")
    if not should_fix:
        lines.append("- (none)")
    else:
        for i, f in enumerate(should_fix, start=1):
            lines.append(f"{i}. [{f.finding_id}] {f.message} (`{f.path}`)")
    lines.append("")
    lines.append("## 4) Structure Check")
    lines.append(f"- Missing required dirs: {_yes_no(flags.get('has_missing_directories'))}")
    instruction_issue = any(flags.get(key) for key in (
        "has_missing_instruction_file", "has_instruction_block_malformed",
        "has_instruction_content_drift", "has_unsafe_instruction_path",
    ))
    lines.append(f"- Instruction files missing/drifted: {_yes_no(instruction_issue)}")
    lines.append(f"- state.md inline graph: {_yes_no(flags.get('has_state_inline_graph'))}")
    lines.append("")
    lines.append("## 5) Action Plan")
    option = f" --{client}" if client != "codex" else ""
    if next_step == "init":
        lines.append("1. Run `init` to restore missing project structure.")
        lines.append(f"2. Re-run `doctor{option}` to verify the project.")
    elif next_step == "sync-instructions":
        lines.append("1. Fix duplicate or unpaired markers before synchronizing.")
        lines.append(
            f"2. Run `sync-instructions{option}` to write the RepoFieldbook short routing block into {instruction_file}."
        )
        lines.append(f"3. Re-run `doctor{option}` to verify the project.")
    elif must_fix:
        lines.append("1. Resolve the MUST_FIX findings identified in this report.")
        lines.append(f"2. Re-run `doctor{option}` to confirm MUST_FIX count is zero.")
    elif should_fix or info:
        lines.append("1. Review SHOULD_FIX and INFO findings within the requested maintenance scope.")
        lines.append(f"2. Re-run `doctor{option}` after making changes.")
    else:
        lines.append("1. No structural fixes needed.")
    lines.append("")
    lines.append("## 6) Findings Detail (Appendix)")
    lines.append("| ID | Severity | Category | File/Path | Rule Source | Issue | Recommendation |")
    lines.append("|---|---|---|---|---|---|---|")
    if findings:
        for f in findings:
            issue = f.message.replace("|", "\\|")
            rec = f.recommendation.replace("|", "\\|")
            lines.append(
                f"| {f.finding_id} | {f.severity} | {f.category} | {f.path} | {f.rule_source} | {issue} | {rec} |"
            )
    else:
        lines.append("| - | - | - | - | - | - | - |")
    lines.append("")
    lines.append("## 7) Broken Links Detail (Appendix)")
    lines.append("| Source File | Unresolved Link | Note |")
    lines.append("|---|---|---|")
    if unresolved_links:
        for src, target in unresolved_links:
            memo = "decision/pipeline broken link (MUST_FIX)" if _requires_link(src) else "general broken link"
            lines.append(f"| {src} | [[{target}]] | {memo} |")
    else:
        lines.append("| - | - | No broken links |")
    lines.append("")
    lines.append("## 8) Frontmatter Check Results (Appendix)")
    lines.append("| File | Severity | Code | Issue |")
    lines.append("|---|---|---|---|")
    fm_issues = [f for f in findings if f.category == "frontmatter"]
    if fm_issues:
        for f in fm_issues:
            msg = f.message.replace("|", "\\|")
            lines.append(f"| {f.path} | {f.severity} | {f.finding_id} | {msg} |")
    else:
        lines.append("| - | - | - | No frontmatter issues |")

    return "\n".join(lines).rstrip() + "\n"


def build_summary(
    scan_file: Path, frontmatter_file: Path, graph_file: Path, report_file: Path,
    project_root: str, user_root: str, graph_text: str,
) -> dict[str, Any]:
    check_time = time.strftime("%Y-%m-%d %H:%M:%S")
    schema_file = Path(__file__).with_name("schema.json")
    scan = _load_json(scan_file)
    frontmatter = _load_json(frontmatter_file)
    schema = _load_json(schema_file)
    graph_stats, unresolved_links = _parse_graph(graph_text)
    client = scan["client"]
    if client not in ("codex", "antigravity", "dsh"):
        raise ValueError("Unknown scan client")
    option = f" --{client}" if client != "codex" else ""
    instruction_file = "AGENTS.override.md" if scan.get("instruction_file") == "AGENTS.override.md" else "AGENTS.md"
    require_integration = bool(scan.get("require_integration"))

    findings: list[Finding] = []

    for item in scan.get("findings", []):
        if not isinstance(item, dict):
            continue
        findings.append(
            Finding(
                finding_id=str(item.get("id", "UNKNOWN")),
                severity=str(item.get("severity", "INFO")),
                category=str(item.get("category", "structure")),
                path=str(item.get("path", "")),
                rule_source=".src/references/directory-layout.md",
                message=str(item.get("message", "")),
                recommendation=str(item.get("recommended_action", f"Fix per recommendation and re-run doctor{option}")),
            )
        )

    for issue in frontmatter.get("issues", []):
        if not isinstance(issue, dict):
            continue
        level = str(issue.get("level", "SHOULD_FIX"))
        sev = "MUST_FIX" if level == "MUST_FIX" else "SHOULD_FIX"
        findings.append(
            Finding(
                finding_id=str(issue.get("code", "FM-UNK")),
                severity=sev,
                category="frontmatter",
                path=str(issue.get("path", "")),
                rule_source=".src/scripts/check-frontmatter.sh",
                message=str(issue.get("message", "")),
                recommendation=f"Fix frontmatter fields and naming rules, then re-run doctor{option}",
            )
        )

    for idx, (src, target) in enumerate(unresolved_links, start=1):
        is_hard_break = _requires_link(src)
        findings.append(
            Finding(
                finding_id=f"GRAPH-{idx:03d}",
                severity="MUST_FIX" if is_hard_break else "INFO",
                category="graph_unresolved_link",
                path=src,
                rule_source=".src/tools/doctor.md",
                message=f"Unresolved link [[{target}]]",
                recommendation="Create the target file or fix the link target name",
            )
        )

    data_root = Path(user_root)
    cutoff = short_term_cutoff()
    due_items = ((path, created) for path, created in short_term_dates(data_root) if created <= cutoff)
    for index, (path, created) in enumerate(due_items, start=1):
        days_overdue = (cutoff - created).days
        findings.append(
            Finding(
                finding_id=f"STM-{index:03d}",
                severity="INFO",
                category="short_term_due_refine",
                path=str(path.relative_to(data_root)),
                rule_source=".src/references/short-term.md",
                message=f"Short-term item due for refine (created {created}, {days_overdue}d overdue).",
                recommendation="Review this short-term item when the user requests refinement",
            )
        )

    must_fix = [f for f in findings if f.severity == "MUST_FIX"]
    should_fix = [f for f in findings if f.severity == "SHOULD_FIX"]
    info = [f for f in findings if f.severity == "INFO"]

    if must_fix:
        status = "FAIL"
    elif should_fix:
        status = "PASS_WITH_WARNINGS"
    else:
        status = "PASS"
    next_step = _next_step(must_fix or should_fix or info, schema)

    flags = scan.get("flags", {}) if isinstance(scan.get("flags"), dict) else {}

    report_text = _build_report(
        status=status,
        next_step=next_step,
        check_time=check_time,
        project_root=project_root,
        user_root=str(data_root),
        graph_file=graph_file,
        graph_stats=graph_stats,
        unresolved_links=unresolved_links,
        findings=findings,
        must_fix=must_fix,
        should_fix=should_fix,
        info=info,
        flags=flags,
        client=client,
        instruction_file=instruction_file,
        require_integration=require_integration,
    )
    write_text_atomic_if_changed(report_file, report_text)

    return {
        "status": status,
        "must_fix": len(must_fix),
        "should_fix": len(should_fix),
        "info": len(info),
        "next_step": next_step,
        "project_root": project_root,
        "data_root": str(data_root),
        "client": client,
        "skill_version": _load_json(Path(__file__).resolve().parents[1] / "manifest.json")["version"],
        "require_integration": require_integration,
        "report_file": str(report_file),
        "scan_file": str(scan_file),
        "frontmatter_file": str(frontmatter_file),
        "graph_file": str(graph_file),
    }


def run(argv: list[str]) -> int:
    scan, metadata, graph, report, summary_file = map(Path, argv[:5])
    project, root, client, require, skip, strict = argv[5:]
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    host = [f"--{client}"] if client != "codex" else []
    integration = ["--require-integration"] if require == "1" else []

    # 所有 Doctor 共用图谱路径，锁覆盖从扫描到写回标记的整个过程。
    with (summary_file.parent / ".doctor.lock").open("a+b") as lock:
        lock.seek(0)
        acquire_file_lock(lock.fileno())
        inherited = (lock.fileno(),) if os.name == "posix" else ()

        def execute(name: str, *args: str, output=subprocess.DEVNULL):
            return subprocess.run(
                ["bash", str(scripts / name), *args], check=True, stdout=output, pass_fds=inherited,
            )

        try:
            execute("scan-structure.sh", "--root", root, "--format", "json", "--output", str(scan),
                    *host, *integration)
            result = execute("check-frontmatter.sh", "--root", root, "--format", "json", output=subprocess.PIPE)
            write_text_atomic_if_changed(metadata, result.stdout.decode("utf-8"))
            # Hook 能随时更新共享图。直接读取本轮生成器的输出，避免再次打开共享文件。
            generator = (("generate-user-data-graph.sh", "--root", root, "--output", str(graph))
                         if skip == "1" else ("maintain-project-state.sh", "--event", "doctor"))
            snapshot = execute(*generator, "--print-graph", output=subprocess.PIPE).stdout.decode("utf-8")
            summary = build_summary(scan, metadata, graph, report, project, root, snapshot)
            write_json_atomic_if_changed(summary_file, summary)
        except (OSError, ValueError, subprocess.CalledProcessError, SystemExit) as exc:
            if client == "codex":
                execute("repo-fieldbook-session-marker.sh", "--event", "doctor-failed")
            write_json_atomic_if_changed(summary_file, {"status": "ERROR", "client": client})
            write_text_atomic_if_changed(report, f"# RepoFieldbook Doctor ({client})\n\nCheck incomplete.\n")
            raise SystemExit(f"Doctor incomplete: {exc}") from exc

        if client == "codex":
            event = "doctor-failed" if summary["status"] == "FAIL" else "doctor"
            execute("repo-fieldbook-session-marker.sh", "--event", event)

    print(json.dumps(summary, ensure_ascii=False))
    print("✅ Doctor completed")
    for key in ("client", "status", "must_fix", "should_fix", "info"):
        print(f"  - {key}: {summary[key]}")
    print(f"  - report: {report}\n  - summary: {summary_file}")
    return 3 if strict == "1" and summary["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
