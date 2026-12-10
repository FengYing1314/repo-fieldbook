#!/bin/bash
# RepoFieldbook shared library
#
# Conventions:
# - The skill root is a global checkout or an installed Codex plugin snapshot.
# - Tracked system files live under .src/ and skills/repo-fieldbook/.
# - User data lives at <project>/.repo-fieldbook/ (maxims/decisions/knowledge/pipelines).
# - Dynamic project state lives at <project>/.repo-fieldbook/state.md.
# - Hidden runtime state lives under <project>/.repo-fieldbook/.state/.

# Resolve home directory reliably across platforms.
# Priority: $HOME > $USERPROFILE (Windows) > cd ~ (tilde expansion).
resolve_home() {
    if [[ -n "${HOME:-}" ]]; then
        to_posix_path "$HOME"
        return 0
    fi
    # Windows: USERPROFILE is always set by the OS.
    if [[ -n "${USERPROFILE:-}" ]]; then
        to_posix_path "$USERPROFILE"
        return 0
    fi
    # Last resort: tilde expansion (works in bash even without HOME).
    local h
    if h="$(cd ~ 2>/dev/null && pwd)"; then
        echo "$h"
        return 0
    fi
    echo "resolve_home: cannot determine home directory" >&2
    return 1
}

# Ensure HOME is set and POSIX-normalized. Call early in scripts that depend on $HOME.
# Exports HOME so child processes (Python, sub-scripts) also see it.
ensure_home() {
    if [[ -z "${HOME:-}" ]]; then
        HOME="$(resolve_home)" || return 1
    else
        HOME="$(to_posix_path "$HOME")"
    fi
    export HOME
}

to_posix_path() {
    local raw_path="$1"
    [[ -n "$raw_path" ]] || {
        echo ""
        return 0
    }

    if [[ "$raw_path" =~ ^[A-Za-z]:[\\/].* ]]; then
        if command -v cygpath >/dev/null 2>&1; then
            cygpath -u "$raw_path"
            return 0
        fi

        local drive rest drive_lower
        drive="${raw_path:0:1}"
        rest="${raw_path:2}"
        rest="${rest//\\//}"
        drive_lower="$(printf '%s' "$drive" | tr 'A-Z' 'a-z')"
        echo "/$drive_lower$rest"
        return 0
    fi

    echo "$raw_path"
}

skill_root_from_script() {
    local script_dir="$1"
    local dir prev_dir
    dir="$(cd "$script_dir" && pwd)"

    local depth=0
    while [[ $depth -lt 50 ]]; do
        if [[ -f "$dir/.src/manifest.json" ]]; then
            echo "$dir"
            return 0
        fi
        prev_dir="$dir"
        dir="$(cd "$dir/.." && pwd)"
        # Reached filesystem root (Unix "/" or Windows drive root "/c").
        [[ "$dir" != "$prev_dir" ]] || break
        depth=$((depth + 1))
    done

    echo "Failed to locate skill root from: $script_dir" >&2
    return 1
}

skill_root() {
    local caller="${1:-$(pwd)}"
    if [[ -n "${REPO_FIELDBOOK_SKILL_ROOT:-}" ]]; then
        to_posix_path "$REPO_FIELDBOOK_SKILL_ROOT"
        return 0
    fi
    if [[ -n "${PLUGIN_ROOT:-}" && -f "$(to_posix_path "$PLUGIN_ROOT")/.src/manifest.json" ]]; then
        to_posix_path "$PLUGIN_ROOT"
        return 0
    fi
    if [[ -d "$caller" ]]; then
        skill_root_from_script "$caller"
    else
        skill_root_from_script "$(dirname "$caller")"
    fi
}

state_root() {
    local caller="${1:-$(pwd)}"
    if [[ -n "${REPO_FIELDBOOK_STATE_ROOT:-}" ]]; then
        local state_dir
        state_dir="$(to_posix_path "$REPO_FIELDBOOK_STATE_ROOT")"
        if [[ "$state_dir" == /* ]]; then
            echo "$state_dir"
        else
            local pr
            pr="$(project_root "$caller")" || { echo "state_root: project_root failed" >&2; return 1; }
            echo "$pr/$state_dir"
        fi
        return 0
    fi

    local data_dir
    data_dir="$(user_data_root "$caller")" || { echo "state_root: user_data_root failed" >&2; return 1; }
    echo "$data_dir/.state"
}

project_data_root_path() {
    echo "$1/.repo-fieldbook"
}

project_root() {
    local caller
    caller="${1:-$(pwd)}"

    if [[ -n "${REPO_FIELDBOOK_PROJECT_ROOT:-}" ]]; then
        local pr_env
        pr_env="$(to_posix_path "$REPO_FIELDBOOK_PROJECT_ROOT")"
        if [[ -d "$pr_env" ]]; then
            (CDPATH= cd -- "$pr_env" && pwd -P)
            return
        fi
        printf 'Invalid REPO_FIELDBOOK_PROJECT_ROOT: %s\n' "$REPO_FIELDBOOK_PROJECT_ROOT" >&2
        return 1
    fi

    # 项目根目录来自调用方所在位置，与插件安装目录无关。
    local start_dir
    if [[ -d "$caller" ]]; then
        start_dir="$caller"
    else
        start_dir="$(dirname "$caller")"
    fi

    # 优先使用当前 Git 工作树内最近的数据目录，避免独立仓库继承父项目数据。
    local dir prev_dir
    start_dir="$(cd "$start_dir" && pwd -P)" || return 1
    dir="$start_dir"
    local depth=0
    while [[ $depth -lt 50 ]]; do
        if [[ -d "$(project_data_root_path "$dir")" ]]; then
            echo "$dir"
            return 0
        fi
        # 子模块和链接工作树会使用 .git 文件。
        [[ ! -e "$dir/.git" && ! -L "$dir/.git" ]] || break
        prev_dir="$dir"
        dir="$(cd "$dir/.." && pwd)"
        [[ "$dir" != "$prev_dir" ]] || break
        depth=$((depth + 1))
    done

    # Fall back to the Git root for initialization in projects that do not yet
    # have a data directory.
    local git_root
    if git_root="$(git -C "$start_dir" rev-parse --show-toplevel 2>/dev/null)"; then
        git_root="$(to_posix_path "$git_root")"
        local sr_check
        if sr_check="$(skill_root "$caller" 2>/dev/null)" && [[ "$git_root" == "$sr_check" ]]; then
            :
        else
            echo "$git_root"
            return 0
        fi
    fi

    # Non-Git projects are supported. Use the caller's directory and let
    # validate_project_root reject unsafe broad locations.
    if [[ -d "$start_dir" ]]; then
        local fallback sr_fallback
        fallback="$(cd "$start_dir" && pwd)"
        if ! sr_fallback="$(skill_root "$caller" 2>/dev/null)" || [[ "$fallback" != "$sr_fallback" ]]; then
            echo "$fallback"
            return 0
        fi
    fi

    echo "project_root: unable to determine project root from '$start_dir'. Set REPO_FIELDBOOK_PROJECT_ROOT or cd into your project." >&2
    return 1
}

user_data_root() {
    if [[ -n "${REPO_FIELDBOOK_DATA_ROOT:-}" ]]; then
        resolve_output_path "$REPO_FIELDBOOK_DATA_ROOT" "" "$PWD"
        return 0
    fi
    local pr
    pr="$(project_root "${1:-$(pwd)}")" || { echo "user_data_root: project_root failed" >&2; return 1; }
    project_data_root_path "$pr"
}

ensure_ignore_all() {
    local dir="$1"
    local ignore_file="$dir/.gitignore"

    if grep -Fxq '*' "$ignore_file" 2>/dev/null; then
        return 0
    fi

    local payload=""
    if [[ -f "$ignore_file" ]]; then
        payload="$(cat "$ignore_file")"
    fi
    payload="${payload}"$'\n''*'

    printf '%s\n' "${payload#$'\n'}" > "$ignore_file"
}

ensure_state_dir() {
    local dir
    dir="${1:-$(state_root "${2:-$(pwd)}")}" || return 1
    dir="$(to_posix_path "$dir")"
    if ! mkdir -p "$dir"; then
        echo "ensure_state_dir: failed to create $dir" >&2
        return 1
    fi
    ensure_ignore_all "$dir"
    echo "$dir"
}

python_bin() {
    local p3
    p3="$(command -v python3 2>/dev/null)" || true
    # Validate python3 is real (Windows Store stub exits non-zero on --version).
    if [[ -n "$p3" ]] && "$p3" --version >/dev/null 2>&1; then
        echo "$p3"
        return 0
    fi
    command -v python
}

# Set up runtime environment for Windows compatibility.
# - Ensures HOME is set (falls back to USERPROFILE on Windows).
# - PYTHONIOENCODING=utf-8: prevents UnicodeEncodeError on GBK terminals
#   when printing emoji/CJK characters.
# - Resolves and exports PYTHON_BIN so callers don't repeat detection.
ensure_python_env() {
    ensure_home || true
    export PYTHONIOENCODING="${PYTHONIOENCODING:-utf-8}"
    if [[ -z "${PYTHON_BIN:-}" ]]; then
        PYTHON_BIN="$(python_bin || true)"
        export PYTHON_BIN
    fi
}

guard_lifecycle_paths() {
    local skill="$1"
    shift
    ensure_python_env
    [[ -n "${PYTHON_BIN:-}" ]] || { echo "Python not found" >&2; return 1; }
    "$PYTHON_BIN" -B - "$skill/.src/core" "$@" <<'PY'
from pathlib import Path
import sys

sys.path.insert(0, sys.argv[1])
from hook_runtime import validate_lifecycle_paths

data_root, state_root = map(Path, sys.argv[2:4])
outputs = sys.argv[4:]
directories = []
if "--directories" in outputs:
    separator = outputs.index("--directories")
    outputs, directories = outputs[:separator], outputs[separator + 1:]
try:
    validate_lifecycle_paths(data_root, state_root, map(Path, outputs), map(Path, directories))
except (OSError, ValueError) as exc:
    sys.exit(f"Refused lifecycle write: {exc}")
PY
}

runtime_now_utc() {
    date -u +"%Y-%m-%dT%H:%M:%SZ"
}

json_get_value() {
    local file="$1"
    local key="$2"
    local default_value="${3:-}"
    local py
    py="$(python_bin)" || {
        echo "$default_value"
        return 0
    }

    "$py" - "$file" "$key" "$default_value" <<'PY'
import json
import sys

file_path, key, default_value = sys.argv[1], sys.argv[2], sys.argv[3]
try:
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
except Exception:
    print(default_value)
    sys.exit(0)

if not isinstance(data, dict):
    print(default_value)
    sys.exit(0)

value = data.get(key)
if value is None:
    print(default_value)
elif isinstance(value, bool):
    print("true" if value else "false")
elif isinstance(value, (int, float)):
    print(value)
elif isinstance(value, str):
    print(value)
else:
    print(default_value)
PY
}

resolve_output_path() {
    local maybe_path="$1"
    local default_path="$2"
    local project_dir="${3:-$(project_root "$(pwd)")}"
    local out
    out="$maybe_path"
    if [[ -z "$out" ]]; then
        out="$default_path"
    fi
    out="$(to_posix_path "$out")"
    if [[ "$out" != /* ]]; then
        out="$project_dir/$out"
    fi
    printf '%s\n' "$out"
}

# Validate that a resolved project root is reasonable.
# Rejects $HOME itself, filesystem root, and /tmp to prevent accidental
# data writes when scripts are invoked from outside a project directory.
validate_project_root() {
    local root="$1"

    if [[ -z "$root" ]]; then
        echo "Refusing to use empty string as project root. Set REPO_FIELDBOOK_PROJECT_ROOT or cd into your project directory first." >&2
        return 1
    fi

    local home_dir
    home_dir="$(resolve_home 2>/dev/null)" || home_dir=""

    case "$root" in
        /|/tmp|/tmp/*)
            echo "Refusing to use '$root' as project root. cd into your project directory first." >&2
            return 1
            ;;
    esac

    if [[ "$root" == "$home_dir" ]]; then
        echo "Refusing to use home directory '$root' as project root. cd into your project directory first." >&2
        return 1
    fi

    # Reject skill root itself — it contains .src/manifest.json but is not a project.
    if [[ -f "$root/.src/manifest.json" ]]; then
        echo "Refusing to use skill root '$root' as project root. cd into your project directory first." >&2
        return 1
    fi

    return 0
}
