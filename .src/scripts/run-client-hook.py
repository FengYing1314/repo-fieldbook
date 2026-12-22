#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
from pathlib import Path
from typing import Any, Mapping


SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(SKILL_ROOT / ".src" / "core"))

import hook_runtime  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a RepoFieldbook plugin hook.")
    hosts = parser.add_mutually_exclusive_group()
    hosts.add_argument("--antigravity", action="store_true")
    hosts.add_argument("--dsh", action="store_true")
    parser.add_argument(
        "--event",
        required=True,
        choices=("session-start", "subagent-start", "post-tool-use"),
    )
    return parser.parse_args()


def read_payload() -> dict[str, Any]:
    try:
        value = json.load(sys.stdin)
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def payload_cwd(payload: Mapping[str, Any]) -> Path:
    raw = payload.get("cwd")
    if isinstance(raw, str) and raw.strip():
        return Path(raw)
    return Path.cwd()


def output_json(payload: Mapping[str, Any]) -> None:
    sys.stdout.write(json.dumps(dict(payload), ensure_ascii=False) + "\n")


def maintain_project(project_root: Path, paths: tuple[str, ...], tool_name: str) -> bool:
    maintain = SKILL_ROOT / ".src" / "scripts" / "maintain-project-state.sh"
    if not maintain.is_file():
        return False
    note = f"posttooluse {tool_name or 'unknown'}: {', '.join(paths)}"
    data_root = hook_runtime.project_data_root_path(project_root)
    env = os.environ.copy()
    env.update(
        {
            "REPO_FIELDBOOK_PROJECT_ROOT": str(project_root),
            "REPO_FIELDBOOK_DATA_ROOT": str(data_root),
            "REPO_FIELDBOOK_STATE_ROOT": str(data_root / ".state"),
            "REPO_FIELDBOOK_SKILL_ROOT": str(SKILL_ROOT),
        }
    )
    try:
        with subprocess.Popen(
            ["bash", str(maintain), "--project-only", "--event", "sync", "--note", note],
            cwd=SKILL_ROOT,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=(os.name == "posix"),
        ) as process:
            try:
                return process.wait(timeout=25) == 0
            except subprocess.TimeoutExpired:
                # 同时结束维护子进程，避免 Hook 返回失败后发生迟到写入。
                if os.name == "posix":
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                else:
                    process.kill()
                process.wait()
                return False
    except OSError:
        return False


def output_maintenance_warning() -> None:
    message = (
        "[RepoFieldbook] Automatic project-state refresh failed after a memory edit. "
        "Continue the original task. Retrying, running Doctor, or repairing the data requires explicit maintenance authorization."
    )
    output_json(
        {
            "systemMessage": message,
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": message,
            },
        }
    )


def session_context(project_root: Path, *, client: str = "codex") -> hook_runtime.HookSemantics | None:
    state_root = hook_runtime.project_data_root_path(project_root) / ".state"
    if state_root.is_symlink() or (state_root / hook_runtime.SESSION_MARKER).is_symlink():
        return None
    manifest = hook_runtime.read_json_object(SKILL_ROOT / ".src" / "manifest.json")
    version = str(manifest.get("version") or "unknown")
    return hook_runtime.session_semantics(project_root, version, state_root=state_root, client=client)


def antigravity_output(event: str, payload: Mapping[str, Any]) -> dict[str, Any]:
    events = {"session-start": "SessionStart", "post-tool-use": "PostToolUse"}
    if event not in events or payload.get("hookEventName") != events[event]:
        return {}
    project = hook_runtime.workspace_project(payload)
    if project is None:
        return {}

    if event == "session-start":
        root, current = payload.get("rootConversationId"), payload.get("conversationId")
        child = isinstance(root, str) and root and isinstance(current, str) and current and root != current
        context = hook_runtime.subagent_semantics(project) if child else session_context(project, client="antigravity")
        if context:
            return {"injectSteps": [{"systemMessage": {"systemMessage": context.additional_context}}]}
    else:
        note = hook_runtime.antigravity_note(payload, project)
        if note and not maintain_project(project, (note,), payload["toolCall"]["name"]):
            # PostToolUse 的标准输出不能注入提醒或覆盖原工具结果。
            print("[RepoFieldbook] Automatic project-state refresh failed.", file=sys.stderr)
    return {}


def dsh_output(event: str, payload: Mapping[str, Any]) -> dict[str, Any]:
    project = hook_runtime.workspace_project(payload)
    if project is None:
        return {}
    if event == "post-tool-use":
        edits = payload.get("edits")
        if not isinstance(edits, list):
            return {}
        # 任一原文改变都刷新整个记忆库，不让后续附件或其他项目路径覆盖有效事件。
        for edit in edits:
            if not isinstance(edit, Mapping) or edit.get("tool") not in ("write", "edit"):
                continue
            note = hook_runtime.edited_note(edit.get("path"), payload["cwd"], project)
            if note:
                return {} if maintain_project(project, (note,), edit["tool"]) else {"failed": True}
        return {}
    context = (hook_runtime.subagent_semantics(project) if event == "subagent-start"
               else session_context(project, client="dsh"))
    return {"context": context.additional_context} if context else {}


def main() -> int:
    args = parse_args()
    payload = read_payload()
    if args.dsh:
        output_json(dsh_output(args.event, payload))
        return 0
    if args.antigravity:
        output_json(antigravity_output(args.event, payload))
        return 0

    cwd = payload_cwd(payload)
    project_root = hook_runtime.find_repo_fieldbook_project(cwd)
    if project_root is None:
        return 0

    if args.event in ("session-start", "subagent-start"):
        semantics = session_context(project_root) if args.event == "session-start" else hook_runtime.subagent_semantics(project_root)
        if semantics is not None:
            output_json(hook_runtime.render_context_output(semantics))
        return 0

    semantics = hook_runtime.post_tool_semantics(
        payload,
        cwd=cwd,
        project_root=project_root,
    )
    if semantics is not None:
        tool_name = payload.get("tool_name")
        maintained = maintain_project(
            project_root,
            semantics.changed_paths,
            tool_name if isinstance(tool_name, str) else "",
        )
        if not maintained:
            output_maintenance_warning()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        # Hooks are optional integration. A malformed payload or local runtime issue
        # must never block the user's editing flow.
        sys.stderr.write(
            "[RepoFieldbook] Optional hook failed. Continue the task; do not retry maintenance or run Doctor automatically.\n"
        )
        raise SystemExit(0)
