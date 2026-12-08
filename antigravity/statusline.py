#!/usr/bin/env -S uv run --no-project --quiet

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RESET = "\033[0m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"
CYAN = "\033[36m"

THIRD_PARTY_MODEL_HINTS = ("claude", "opus", "sonnet", "haiku", "gpt", "o1", "o3", "o4", "codex")


def paint(text: str, color: str) -> str:
    return f"{color}{text}{RESET}"


def read_int_file(path: Path) -> int:
    try:
        return int(path.read_text().strip())
    except (OSError, ValueError):
        return 0


def detect_git_operation(git_dir: Path) -> tuple[str, int, int]:
    rebase_merge_dir = git_dir / "rebase-merge"
    if rebase_merge_dir.exists():
        step = read_int_file(rebase_merge_dir / "msgnum")
        total = read_int_file(rebase_merge_dir / "end")
        op = "rebase-i" if (rebase_merge_dir / "interactive").exists() else "rebase-m"
        return op, step, total

    rebase_apply_dir = git_dir / "rebase-apply"
    if rebase_apply_dir.exists():
        step = read_int_file(rebase_apply_dir / "next")
        total = read_int_file(rebase_apply_dir / "last")
        if (rebase_apply_dir / "rebasing").exists():
            op = "rebase"
        elif (rebase_apply_dir / "applying").exists():
            op = "am"
        else:
            op = "am/rebase"
        return op, step, total

    if (git_dir / "MERGE_HEAD").exists():
        return "merge", 0, 0
    if (git_dir / "CHERRY_PICK_HEAD").exists():
        return "cherry-pick", 0, 0
    if (git_dir / "REVERT_HEAD").exists():
        return "revert", 0, 0
    if (git_dir / "BISECT_LOG").exists():
        return "bisect", 0, 0

    return "", 0, 0


def get_git_info(directory: Path) -> tuple[bool, str, dict]:
    """Returns (is_git_repo, location, status_counts)."""
    try:
        rev = subprocess.run(
            ["git", "-C", str(directory), "rev-parse", "--git-dir", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            timeout=2,
        )
        if rev.returncode != 0:
            return False, "", {}

        lines = rev.stdout.strip().splitlines()
        if len(lines) < 2 or lines[1].strip() != "true":
            return False, "", {}

        git_dir = Path(lines[0])
        if not git_dir.is_absolute():
            git_dir = directory / git_dir

        operation, step, total_steps = detect_git_operation(git_dir)

        status = subprocess.run(
            [
                "git",
                "-C",
                str(directory),
                "--no-optional-locks",
                "status",
                "--porcelain=v2",
                "--branch",
                "--show-stash",
                "-z",
            ],
            capture_output=True,
            timeout=2,
        )
        if status.returncode != 0:
            return False, "", {}

        branch = ""
        oid = ""
        ahead = behind = stash = 0
        conflicted = staged = dirty = untracked = 0

        records = iter(status.stdout.split(b"\0"))
        for record in records:
            if not record:
                continue
            if record.startswith(b"# branch.head "):
                branch = record[14:].decode(errors="replace")
            elif record.startswith(b"# branch.oid "):
                oid = record[13:].decode(errors="replace")
            elif record.startswith(b"# branch.ab "):
                parts = record.split()
                if len(parts) >= 4:
                    ahead = abs(int(parts[2]))
                    behind = abs(int(parts[3]))
            elif record.startswith(b"# stash "):
                stash = int(record[8:])
            elif record.startswith((b"1 ", b"2 ")):
                if len(record) >= 4:
                    if record[2:3] != b".":
                        staged += 1
                    if record[3:4] != b".":
                        dirty += 1
                if record.startswith(b"2 "):
                    next(records, None)  # Rename/copy includes a second NUL-delimited path.
            elif record.startswith(b"u "):
                conflicted += 1
            elif record.startswith(b"? "):
                untracked += 1

        if not branch or branch == "(detached)":
            if oid and oid != "(initial)":
                location = f"@{oid[:7]}"
            else:
                location = "detached"
        else:
            location = branch

        return True, location, {
            "conflicted": conflicted,
            "staged": staged,
            "dirty": dirty,
            "untracked": untracked,
            "stash": stash,
            "ahead": ahead,
            "behind": behind,
            "operation": operation,
            "step": step,
            "total_steps": total_steps,
        }
    except (OSError, ValueError, subprocess.SubprocessError):
        return False, "", {}


def select_weekly_quota(quota: object, model_label: str) -> tuple[str, str] | None:
    """Returns (display_text, ansi_color) for the active model's weekly quota, or None."""
    if not isinstance(quota, dict) or not quota:
        return None

    weekly_buckets = {
        k: v
        for k, v in quota.items()
        if isinstance(k, str)
        and "weekly" in k.lower()
        and isinstance(v, dict)
        and not v.get("disabled")
    }
    if not weekly_buckets:
        return None

    model_lower = model_label.lower()
    is_third_party = any(hint in model_lower for hint in THIRD_PARTY_MODEL_HINTS)

    preferred_keys = (
        ("3p-weekly", "gemini-weekly") if is_third_party else ("gemini-weekly", "3p-weekly")
    )
    entry = None
    for key in preferred_keys:
        if key in weekly_buckets:
            entry = weekly_buckets[key]
            break
    if entry is None:
        entry = next(iter(weekly_buckets.values()))

    fraction = entry.get("remaining_fraction")
    if isinstance(fraction, (int, float)):
        pct = round(max(0.0, min(1.0, float(fraction))) * 100)
        if pct <= 20:
            color = RED
        elif pct <= 50:
            color = YELLOW
        else:
            color = GREEN
        return f"week {pct}%", color

    amount = entry.get("remaining_amount")
    if isinstance(amount, (int, float)):
        text = str(int(amount)) if float(amount).is_integer() else f"{amount:g}"
        return f"week {text}", GREEN

    return None


def main() -> None:
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            data = {}
    except (json.JSONDecodeError, ValueError):
        data = {}

    workspace = data.get("workspace") or {}
    cwd_str = workspace.get("current_dir") or data.get("cwd") or "."
    current_dir = Path(cwd_str)
    short_path = current_dir.name or str(current_dir)

    model_obj = data.get("model") or {}
    model_name = model_obj.get("display_name") or model_obj.get("id") or "unknown"
    model_match_str = " ".join(
        str(v) for v in (model_obj.get("display_name"), model_obj.get("id")) if v
    )

    parts: list[str] = []

    # Folder
    parts.append(paint(f"📁 {short_path}", CYAN))

    # Git info if available
    is_git, location, git_status = get_git_info(current_dir)
    if is_git:
        git_parts = [paint("🌿 ", YELLOW)]
        if location.startswith("@"):
            git_parts.append(paint(location, GREEN))
        else:
            git_parts.append(paint(location, YELLOW))

        if git_status.get("operation"):
            git_parts.append(paint(f" {git_status['operation']}", RED))
            if git_status.get("step") and git_status.get("total_steps"):
                git_parts.append(
                    paint(f" {git_status['step']}/{git_status['total_steps']}", RED)
                )

        if git_status.get("behind", 0) > 0:
            git_parts.append(paint(f" ⇣{git_status['behind']}", CYAN))
        if git_status.get("ahead", 0) > 0:
            git_parts.append(paint(f" ⇡{git_status['ahead']}", CYAN))
        if git_status.get("stash", 0) > 0:
            git_parts.append(paint(f" *{git_status['stash']}", YELLOW))
        if git_status.get("conflicted", 0) > 0:
            git_parts.append(paint(f" ~{git_status['conflicted']}", RED))
        if git_status.get("staged", 0) > 0:
            git_parts.append(paint(f" +{git_status['staged']}", GREEN))
        if git_status.get("dirty", 0) > 0:
            git_parts.append(paint(f" !{git_status['dirty']}", RED))
        if git_status.get("untracked", 0) > 0:
            git_parts.append(paint(f" ?{git_status['untracked']}", BLUE))

        parts.append("".join(git_parts))

    # Model
    parts.append(paint(f"🤖 {model_name}", MAGENTA))

    # Weekly allowance
    weekly = select_weekly_quota(data.get("quota"), model_match_str)
    if weekly is not None:
        weekly_text, weekly_color = weekly
        parts.append(paint(f"🔋 {weekly_text}", weekly_color))

    print(" ".join(parts))


if __name__ == "__main__":
    main()
