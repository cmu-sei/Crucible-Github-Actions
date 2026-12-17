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


# Same rule as the action's gate step: `-rc` ending the tag or followed by a
# non-letter (`-rc1`, `-rc.2`, `-RC-3`), so `-rcache` doesn't count. "Letter"
# is any Unicode letter, as `[:alpha:]` is under the runner's UTF-8 locale.
_RELEASE_CANDIDATE_RE = re.compile(r"-rc(?![^\W\d_])", re.IGNORECASE)


def is_release_candidate(tag: str) -> bool:
    return bool(_RELEASE_CANDIDATE_RE.search(tag))


def previous_tag(repo_dir: Path, target_tag: str) -> Optional[str]:
    """Return the tag immediately preceding `target_tag` in version order.

    For a final release, release-candidate tags are passed over: the chart
    never took them (the action skips pre-releases), and `git` version sort
    puts `4.0.0-rc1` after `4.0.0`, so `4.0.1` would otherwise be diffed
    against `4.0.0-rc1`.

    None when target is not in the tag list or no earlier tag qualifies.
    """
    tags = list_tags(repo_dir)
    try:
        idx = tags.index(target_tag)
    except ValueError:
        return None
    earlier = tags[idx + 1 :]
    if not is_release_candidate(target_tag):
        earlier = [tag for tag in earlier if not is_release_candidate(tag)]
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
