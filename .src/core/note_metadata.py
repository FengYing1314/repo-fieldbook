from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from typing import Iterable, Iterator


SHORT_TERM_TTL_DAYS = 7
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


def parse_frontmatter(lines: Iterable[str]) -> tuple[dict[str, object] | None, list[str], str | None]:
    lines = iter(lines)
    if next(lines, "").strip() != "---":
        return None, [], None

    fm_lines = []
    for line in lines:
        if line.strip() == "---":
            break
        fm_lines.append(line.rstrip("\n"))
    else:
        return None, [], "unclosed"

    data: dict[str, object] = {}
    errors: list[str] = []
    current_key: str | None = None
    mode: str | None = None

    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        stripped = line.strip()

        if mode == "block":
            if line.startswith((" ", "\t")) or not stripped:
                if stripped:
                    prev = data.get(current_key or "", "")
                    assert isinstance(prev, str)
                    data[current_key or ""] = (prev + "\n" if prev else "") + line.lstrip()
                i += 1
                continue
            mode = None
            current_key = None
            continue

        if mode == "list":
            if line.lstrip().startswith("- "):
                item = line.split("- ", 1)[1].strip().strip('"').strip("'")
                items = data.get(current_key or "")
                if not isinstance(items, list):
                    errors.append(f"malformed list item: {line}")
                elif item:
                    items.append(item)
                i += 1
                continue
            if line.startswith((" ", "\t")):
                errors.append(f"malformed list item: {line}")
                i += 1
                continue
            mode = None
            current_key = None
            continue

        if not stripped or stripped.startswith("#"):
            i += 1
            continue

        if ":" not in line:
            errors.append(f"malformed line: {line}")
            i += 1
            continue

        key, value = map(str.strip, line.split(":", 1))
        if not key:
            errors.append(f"empty key line: {line}")
            i += 1
            continue
        if key in data:
            errors.append(f"duplicate key: {key}")
            i += 1
            continue

        current_key = key
        if value in {"|", ">", "|-", ">-", "|+", ">+"}:
            data[key] = ""
            mode = "block"
        elif not value:
            data[key] = []
            mode = "list"
        elif value.startswith("[") and value.endswith("]"):
            items = [item.strip().strip('"').strip("'") for item in value[1:-1].split(",")]
            data[key] = [item for item in items if item]
        else:
            data[key] = value.strip('"').strip("'")
        i += 1

    return data, errors, None


def parse_date(value: object) -> dt.date | None:
    if not isinstance(value, str) or not DATE_RE.fullmatch(value):
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None


def short_term_dates(data_root: Path) -> Iterator[tuple[Path, dt.date]]:
    """读取有可用创建日期且未标记为 seed 的短期条目。"""
    short_term = data_root / "short-term"
    if short_term.is_symlink():
        return
    for path in sorted(short_term.rglob("*.md")):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            with path.open(encoding="utf-8", errors="replace") as stream:
                metadata, _, _ = parse_frontmatter(stream)
        except OSError:
            continue
        if metadata is None:
            continue
        tags = metadata.get("tags")
        if isinstance(tags, list) and any(tag.casefold() == "seed" for tag in tags):
            continue
        created = parse_date(metadata.get("created"))
        if created is not None:
            yield path, created


def short_term_cutoff(today: dt.date | None = None, ttl_days: int = SHORT_TERM_TTL_DAYS) -> dt.date:
    current = today if today is not None else dt.datetime.now(dt.timezone.utc).date()
    return current - dt.timedelta(days=ttl_days)


def count_due_short_term(
    data_root: Path, *, today: dt.date | None = None, ttl_days: int = SHORT_TERM_TTL_DAYS
) -> tuple[int, int]:
    cutoff = short_term_cutoff(today, ttl_days)
    total = 0
    due = 0
    for _, created in short_term_dates(data_root):
        total += 1
        due += created <= cutoff
    return total, due
