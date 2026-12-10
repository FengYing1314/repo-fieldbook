from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterator, List, Tuple

if __name__ == "__main__":
    # 直接运行迁移入口时也不在插件目录生成导入缓存。
    sys.dont_write_bytecode = True

from hook_runtime import write_json_atomic_if_changed, write_text_atomic_if_changed


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Safely migrate RepoFieldbook project data.")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--skill-root", type=Path, required=True)
    parser.add_argument("--state-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--actions", type=Path, required=True)
    parser.add_argument("--backup-dir", type=Path, required=True)
    parser.add_argument("--client", required=True)
    parser.add_argument("--cleanup-legacy", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def load_json(path: Path) -> Dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def path_exists(path: Path) -> bool:
    return path.is_symlink() or path.exists()


def paths_overlap(left: Path, right: Path) -> bool:
    return left == right or left in right.parents or right in left.parents


def copy_file_atomic(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, raw_tmp = tempfile.mkstemp(
        prefix=destination.name + ".",
        suffix=".tmp",
        dir=str(destination.parent),
    )
    os.close(fd)
    tmp = Path(raw_tmp)
    try:
        shutil.copy2(str(source), str(tmp))
        # 目标在计划后出现时保留它，避免覆盖用户或并发迁移写入的内容。
        os.link(str(tmp), str(destination))
    finally:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass


def iter_seed_files(skill_root: Path) -> Iterator[Tuple[Path, Path]]:
    template_root = skill_root / ".src" / "templates"
    for source in sorted((template_root / "maxims").glob("*.md")):
        if source.is_file():
            yield source, Path("maxims") / source.name
    for source in sorted((template_root / "pipelines").glob("run-when-*.md")):
        if source.is_file():
            yield source, Path("pipelines") / source.name
    knowledge_root = template_root / "knowledge"
    if knowledge_root.is_dir():
        for source in sorted(knowledge_root.rglob("*")):
            if source.is_file():
                yield source, Path("knowledge") / source.relative_to(knowledge_root)


def path_inventory(path: Path) -> List[Tuple[str, str, str]]:
    if path.is_symlink():
        return [(".", "symlink", os.readlink(str(path)))]
    if path.is_file():
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        return [(".", "file", digest)]
    if not path.is_dir():
        raise ValueError(f"legacy path is missing or not a regular file, directory, or link: {path}")
    inventory = [(".", "dir", "")]
    for item in sorted(path.rglob("*")):
        relative = item.relative_to(path).as_posix()
        if item.is_symlink():
            inventory.append((relative, "symlink", os.readlink(str(item))))
        elif item.is_file():
            inventory.append((relative, "file", hashlib.sha256(item.read_bytes()).hexdigest()))
        elif item.is_dir():
            inventory.append((relative, "dir", ""))
    return inventory


def render_report(summary: Dict[str, Any]) -> str:
    counts = summary["counts"]
    lines = [
        "# RepoFieldbook Migrate Report",
        "",
        "## Result",
        f"- Status: {summary['status']}",
        f"- Client: {summary['client']}",
        f"- Dry-run: {'yes' if summary['dry_run'] else 'no'}",
        f"- Cleanup legacy: {'yes' if summary['cleanup_legacy'] else 'no'}",
        f"- Data root: `{summary['user_data_root']}`",
        "",
        "## Changes",
        f"- Directories created/planned: {counts['created_dirs']}",
        f"- State files copied/planned: {counts['migrated_files']}",
        f"- Missing seed files created/planned: {counts['created_seed_files']}",
        f"- Legacy locations backed up: {counts['backed_up_legacy_paths']}",
        f"- Legacy locations removed: {counts['removed_legacy_paths']}",
        "",
        "Customized pipeline, maxim, and knowledge seed content is project-owned and was not replaced.",
        "The project-root `.state/` is retained unless `--cleanup-legacy` is explicit and the backup verifies.",
        "",
        "## Next step",
        "Run `repo-fieldbook doctor` for the selected client.",
    ]
    return "\n".join(lines).rstrip() + "\n"


def run(args: argparse.Namespace) -> int:
    root = args.root.resolve(strict=False)
    project_root = args.project_root.resolve(strict=False)
    skill_root = args.skill_root.resolve(strict=False)
    state_dir = args.state_dir.resolve(strict=False)
    schema = load_json(skill_root / ".src" / "core" / "schema.json")
    required_dirs = [str(value) for value in schema.get("required_dirs", [])]
    optional_dirs = [str(value) for value in schema.get("optional_dirs", [])]
    backup_dir = args.backup_dir.parent.resolve(strict=False) / args.backup_dir.name
    report_paths = (args.actions, args.summary, args.report)
    report_targets = [path.resolve(strict=False) for path in report_paths]
    for index, report_target in enumerate(report_targets):
        if any(paths_overlap(report_target, other) for other in report_targets[:index]):
            raise ValueError(f"migration reports overlap: {report_target}")

    actions: Dict[str, Any] = {
        "dry_run": args.dry_run,
        "cleanup_legacy": args.cleanup_legacy,
        "created_dirs": [],
        "migrated_files": [],
        "created_seed_files": [],
        "backed_up_legacy_paths": [],
        "removed_legacy_paths": [],
    }
    legacy_state = project_root / ".state"
    copy_legacy_state = path_exists(legacy_state) and legacy_state != state_dir and (
        not legacy_state.is_dir() or legacy_state.resolve(strict=False) != state_dir
    )
    cleanup_state = args.cleanup_legacy and copy_legacy_state
    backup = backup_dir / "legacy-01-.state"
    if cleanup_state:
        if path_exists(backup_dir):
            raise ValueError(f"backup directory already exists: {backup_dir}")
        if any(path_exists(parent) and not parent.is_dir() for parent in backup_dir.parents):
            raise ValueError(f"backup directory requires an existing file as a parent: {backup_dir}")
        if any(paths_overlap(backup_dir, path) for path in report_targets):
            raise ValueError(f"backup directory overlaps a migration report: {backup_dir}")
        protected = [root, skill_root, state_dir, backup_dir, *report_targets]
        protected.extend(Path(os.path.abspath(path)) for path in (args.root, args.state_dir, *report_paths))
        if any(paths_overlap(legacy_state, path) for path in protected):
            raise ValueError(f"legacy path overlaps an active path or backup directory: {legacy_state}")

    copies: Dict[Path, Path] = {}
    required_parents = set()

    def destination_exists(path: Path) -> bool:
        if path in copies:
            return True
        if not path_exists(path):
            return False
        if cleanup_state:
            resolved = path.resolve(strict=False)
            if resolved == legacy_state or legacy_state in resolved.parents:
                raise ValueError(f"migration output resolves into legacy data being removed: {path}")
        return True

    def ensure_dir(path: Path) -> None:
        if destination_exists(path):
            if not path.is_dir():
                raise ValueError(f"migration directory is occupied by a non-directory: {path}")
            return
        if any(path_exists(parent) and not parent.is_dir() for parent in path.parents):
            raise ValueError(f"migration directory requires an existing file as a parent: {path}")
        required_parents.add(path)
        actions["created_dirs"].append(str(path))

    def add_copy(source: Path, path: Path) -> None:
        if path.parent.resolve(strict=False) != path.parent:
            raise ValueError(f"migration output has a redirected parent: {path}")
        if path in required_parents or any(
            parent in copies or (path_exists(parent) and not parent.is_dir())
            for parent in path.parents
        ):
            raise ValueError(f"migration file and directory destinations overlap: {path}")
        required_parents.update(path.parents)
        copies[path] = source

    ensure_dir(root)
    for directory in required_dirs:
        ensure_dir(root / directory)
    for directory in optional_dirs:
        ensure_dir(root / directory)
        for child in required_dirs:
            ensure_dir(root / directory / child)

    if copy_legacy_state:
        for source in sorted(legacy_state.rglob("*")):
            if not source.is_file():
                continue
            destination = state_dir / source.relative_to(legacy_state)
            if not destination_exists(destination) and destination not in report_targets:
                add_copy(source, destination)
                actions["migrated_files"].append({"from": str(source), "to": str(destination), "mode": "state-copied"})

    for source, relative in iter_seed_files(skill_root):
        destination = root / relative
        if destination_exists(destination):
            continue
        add_copy(source, destination)
        actions["created_seed_files"].append(str(destination))

    gitignore = root / ".gitignore"
    create_gitignore = not destination_exists(gitignore)
    if create_gitignore:
        actions["created_seed_files"].append(str(gitignore))

    if any(
        target.is_dir() or target in required_parents or target == gitignore
        or any(paths_overlap(target, copy) for copy in copies)
        for target in report_targets
    ):
        raise ValueError("migration reports overlap migration data destinations")
    if cleanup_state and (
        backup_dir in required_parents or paths_overlap(backup_dir, gitignore)
        or any(paths_overlap(backup_dir, path) for path in copies)
    ):
        raise ValueError(f"backup directory overlaps migration outputs: {backup_dir}")
    if not args.dry_run:
        for path in actions["created_dirs"]:
            Path(path).mkdir(parents=True, exist_ok=True)
        for destination, source in copies.items():
            copy_file_atomic(source, destination)
        if create_gitignore:
            with gitignore.open("x", encoding="utf-8") as stream:
                stream.write("# Runtime state (reports, markers, caches, graph snapshots)\n.state/\n")
        if cleanup_state:
            # 先验证项目根目录 .state 的完整备份，再移除原目录项。
            backup_dir.mkdir(parents=True, exist_ok=False)
            if legacy_state.is_symlink():
                backup.symlink_to(os.readlink(str(legacy_state)), target_is_directory=legacy_state.is_dir())
            elif legacy_state.is_dir():
                shutil.copytree(str(legacy_state), str(backup), symlinks=True)
            else:
                shutil.copy2(str(legacy_state), str(backup), follow_symlinks=False)

            if (
                legacy_state.parent.resolve(strict=False) != project_root
                or path_inventory(legacy_state) != path_inventory(backup)
            ):
                raise RuntimeError(f"backup verification failed: {legacy_state}")
            if not legacy_state.is_symlink() and legacy_state.is_dir():
                shutil.rmtree(str(legacy_state))
            else:
                legacy_state.unlink()
    if cleanup_state:
        actions["backed_up_legacy_paths"].append({"source": str(legacy_state), "backup": str(backup)})
        actions["removed_legacy_paths"].append(str(legacy_state))

    status = "PLANNED" if args.dry_run else "DONE"
    counts = {
        key: len(actions[key])
        for key in (
            "created_dirs",
            "migrated_files",
            "created_seed_files",
            "backed_up_legacy_paths",
            "removed_legacy_paths",
        )
    }
    summary: Dict[str, Any] = {
        "status": status,
        "client": args.client,
        "dry_run": args.dry_run,
        "cleanup_legacy": args.cleanup_legacy,
        "user_data_root": str(root),
        "backup_dir": str(args.backup_dir),
        "counts": counts,
        "next_action": "run doctor",
    }

    if args.dry_run:
        print(json.dumps({"summary": summary, "actions": actions}, ensure_ascii=False, indent=2))
        return 0

    state_dir.mkdir(parents=True, exist_ok=True)
    write_json_atomic_if_changed(args.actions, actions)
    write_json_atomic_if_changed(args.summary, summary)
    write_text_atomic_if_changed(args.report, render_report(summary))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(run(parse_args()))
    except Exception as exc:  # noqa: BLE001
        print(
            f"Migration stopped safely: {exc}. Legacy cleanup was not started unless every backup had verified.",
            file=sys.stderr,
        )
        raise SystemExit(1)
