#!/usr/bin/env python3
"""Verify global SOP and agent skill reference markdown stay viewable in one read.

The strictest harness view tool truncates files larger than 20 KB (20480
bytes), so an always-on SOP or a skill's "load this reference" pointer to an
oversized file breaks mid-flow. ``home/readonly_AGENTS.md`` and every
non-``SKILL.md`` markdown file under ``home/exact_dot_agents/`` must stay under
that bound; approaching it is a sprawl signal — split or disclose sections
behind pointers instead of trimming qualifiers (see `k-writing-great-skills`).

``SKILL.md`` files are exempt: harnesses deliver them through their skill
loaders, not the size-capped view tool.

Usage:
    verify_agent_file_sizes.py [REPO_ROOT]

Exit status is non-zero when ``home/readonly_AGENTS.md`` or any non-``SKILL.md``
markdown file under ``home/exact_dot_agents/`` is 20480 bytes or larger.
"""

from __future__ import annotations

import sys
from pathlib import Path

MAX_BYTES = 20480
WARN_BYTES = 18432
AGENT_TREE = Path("home/exact_dot_agents")
GLOBAL_SOP = Path("home/readonly_AGENTS.md")
# chezmoi attribute prefixes that may precede the deployed basename.
NAME_PREFIXES = ("readonly_", "private_", "executable_")


def deployed_basename(path: Path) -> str:
    name = path.name
    for prefix in NAME_PREFIXES:
        if name.startswith(prefix):
            name = name[len(prefix) :]
    return name


def _gated_files(repo_root: Path) -> list[Path]:
    files: list[Path] = []
    sop = repo_root / GLOBAL_SOP
    if sop.is_file():
        files.append(sop)
    agent_dir = repo_root / AGENT_TREE
    if agent_dir.is_dir():
        for path in sorted(agent_dir.rglob("*.md")):
            if deployed_basename(path) != "SKILL.md":
                files.append(path)
    return files


def oversized_files(repo_root: Path) -> list[tuple[Path, int]]:
    """Return (path, size) for every gated agent markdown file at/over the bound."""
    offenders: list[tuple[Path, int]] = []
    for path in _gated_files(repo_root):
        size = path.stat().st_size
        if size >= MAX_BYTES:
            offenders.append((path.relative_to(repo_root), size))
    return offenders


def warning_files(repo_root: Path) -> list[tuple[Path, int]]:
    """Return (path, size) for every gated file inside the warning band."""
    warnings: list[tuple[Path, int]] = []
    for path in _gated_files(repo_root):
        size = path.stat().st_size
        if WARN_BYTES <= size < MAX_BYTES:
            warnings.append((path.relative_to(repo_root), size))
    return warnings


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv
    repo_root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    if not (repo_root / AGENT_TREE).is_dir():
        print(f"verify_agent_file_sizes: missing {AGENT_TREE} under {repo_root}", file=sys.stderr)
        return 1
    offenders = oversized_files(repo_root)
    for path, size in warning_files(repo_root):
        print(f"verify_agent_file_sizes: warning: {size:>6}  {path} (>= {WARN_BYTES} bytes; split soon)")
    if offenders:
        print(
            f"verify_agent_file_sizes: {len(offenders)} file(s) at/over {MAX_BYTES} bytes "
            "(harness view tools truncate them; split or disclose behind pointers):",
            file=sys.stderr,
        )
        for path, size in offenders:
            print(f"  {size:>6}  {path}", file=sys.stderr)
        return 1
    print(f"verify_agent_file_sizes: all agent markdown files under {MAX_BYTES} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
