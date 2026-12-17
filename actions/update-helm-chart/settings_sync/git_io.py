"""Thin wrapper around `git` subprocess calls. Mockable in tests."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import List, Optional


def list_tags(repo_dir: Path) -> List[str]:
    result = subprocess.run(
        ["git", "-C", str(repo_dir), "tag", "--list", "--sort=-v:refname"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return []
    return [line for line in result.stdout.splitlines() if line.strip()]


# A pre-release label right after the tag's first X.Y.Z (`4.0.0-rc1`,
# `v4.0.0-beta.2`), so build metadata (`4.0.0+build.2026.12.17-dev`) isn't. Only
# these labels: post-release builds such as `2.3.4-hotfix2` or `1.8.3-dbg01`
# do reach the chart, so they stay eligible as a baseline.
_PRERELEASE_TAG_RE = re.compile(
    r"[^0-9]*\d+\.\d+\.\d+-(?:rc|alpha|beta|preview|dev)(?![a-z])",
    re.IGNORECASE | re.ASCII,
)


def is_prerelease_tag(tag: str) -> bool:
    return bool(_PRERELEASE_TAG_RE.match(tag))


def previous_tag(repo_dir: Path, target_tag: str) -> Optional[str]:
    """Return the tag immediately preceding `target_tag` in version order.

    For a final release, the previous final release is preferred over any
    pre-release tag in between: the action skips pre-releases, so their
    settings never reached the chart, and `git` version sort puts `4.0.0-rc1`
    after `4.0.0`, so `4.0.1` would otherwise be diffed against `4.0.0-rc1`.
    When only pre-release tags precede it, the nearest one is used.

    None when target is not in the tag list or is the oldest tag.
    """
    tags = list_tags(repo_dir)
    try:
        idx = tags.index(target_tag)
    except ValueError:
        return None
    earlier = tags[idx + 1 :]
    if not is_prerelease_tag(target_tag):
        finals = [tag for tag in earlier if not is_prerelease_tag(tag)]
        if finals:
            return finals[0]
    return earlier[0] if earlier else None


def show_file_at_ref(
    repo_dir: Path, ref: str, file_path: str
) -> Optional[str]:
    """Return the content of `file_path` at `ref`, or None if not present."""
    result = subprocess.run(
        ["git", "-C", str(repo_dir), "show", f"{ref}:{file_path}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    return result.stdout
