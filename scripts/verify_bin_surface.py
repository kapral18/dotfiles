#!/usr/bin/env python3
"""Verify comma commands have Fish completions, owned libraries, and no repo scripts/ runtime deps.

Usage: verify_bin_surface.py [REPO_ROOT]
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_SCRIPTS_REF_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])chezmoi/scripts/|\.chezmoi\.(?:workingTree|sourceDir)[^\n]*(?<![A-Za-z0-9_.-])scripts/"
)
PARENT_SCRIPTS_REF_RE = re.compile(r"\.\./scripts/")
TEMPLATE_INCLUDE_SCRIPTS_RE = re.compile(r'\{\{-?\s*include\s+"\.\./scripts/[^"]+"\s*-?\}\}')
# ,doctor inspects the live chezmoi checkout and guards this lookup with `[ -f "$helper" ] || return 1`.
ALLOWED_PARENT_SCRIPTS: dict[str, tuple[re.Pattern[str], ...]] = {
    "home/exact_lib/exact_,doctor/main.sh": (
        re.compile(r"\.\./scripts/managed_config_manifest\.py(?![A-Za-z0-9_./-])"),
    ),
}


@dataclass(frozen=True)
class CommandSurface:
    """A comma command and its required Fish completion."""

    name: str
    source: Path
    fish_completion: Path


@dataclass(frozen=True)
class CommandLibrary:
    """A deployed internal library directory for one comma command."""

    name: str
    source: Path


def _command_name(path: Path) -> str:
    name = path.name.removeprefix("executable_,")
    if name.endswith(".tmpl"):
        name = name.removesuffix(".tmpl")
    return name


def _command_token(name: str) -> str:
    return f",{name}"


def discover_commands(repo_root: Path) -> list[CommandSurface]:
    """Return comma commands declared directly under ``home/exact_bin``."""

    bin_dir = repo_root / "home" / "exact_bin"
    completion_dir = repo_root / "home" / "dot_config" / "fish" / "completions"
    commands: list[CommandSurface] = []
    for source in sorted(bin_dir.glob("executable_,*")):
        if not source.is_file():
            continue
        name = _command_name(source)
        commands.append(
            CommandSurface(
                name=name,
                source=source,
                fish_completion=completion_dir / f"readonly_,{name}.fish",
            )
        )
    return commands


def discover_command_libraries(repo_root: Path) -> list[CommandLibrary]:
    """Return deployed command internals declared under ``home/exact_lib/exact_,<name>``."""

    lib_dir = repo_root / "home" / "exact_lib"
    libraries: list[CommandLibrary] = []
    for source in sorted(lib_dir.iterdir() if lib_dir.is_dir() else []):
        if not source.is_dir():
            continue
        source_name = source.name
        if source_name.startswith("exact_"):
            source_name = source_name.removeprefix("exact_")
        if not source_name.startswith(","):
            continue
        libraries.append(CommandLibrary(name=source_name.removeprefix(","), source=source))
    return libraries


def _command_references_library(command: CommandSurface, library_name: str) -> bool:
    try:
        source = command.source.read_text(encoding="utf-8")
    except OSError:
        return False
    return f"lib/,{library_name}/" in source


def check_bin_surface(repo_root: Path) -> list[str]:
    """Return human-readable failures for command-surface drift."""

    failures: list[str] = []

    commands = discover_commands(repo_root)
    command_names = {command.name for command in commands}

    for command in commands:
        display = _command_token(command.name)
        if not command.fish_completion.is_file():
            failures.append(f"{display}: missing Fish completion {command.fish_completion.relative_to(repo_root)}")

    for library in discover_command_libraries(repo_root):
        if library.name not in command_names and not any(
            _command_references_library(command, library.name) for command in commands
        ):
            failures.append(
                f",{library.name}: command library {library.source.relative_to(repo_root)} "
                "has no matching command or explicit launcher reference"
            )

    for rel_dir in ("home/exact_bin", "home/exact_lib"):
        base = repo_root / rel_dir
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            rel = path.relative_to(repo_root).as_posix()
            parent_text = TEMPLATE_INCLUDE_SCRIPTS_RE.sub("", text) if path.name.endswith(".tmpl") else text
            for allowed in ALLOWED_PARENT_SCRIPTS.get(rel, ()):
                parent_text = allowed.sub("", parent_text)
            if REPO_SCRIPTS_REF_RE.search(text) or PARENT_SCRIPTS_REF_RE.search(parent_text):
                failures.append(
                    f"{rel}: deployed file references repo-only scripts/ path; "
                    "move helper under home/exact_lib/ or inline via chezmoi template include"
                )

    return failures


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 1:
        print("Usage: verify_bin_surface.py [REPO_ROOT]", file=sys.stderr)
        return 2

    repo_root = Path(args[0]).expanduser().resolve() if args else Path(__file__).resolve().parent.parent
    if not (repo_root / "home" / "exact_bin").is_dir():
        print(f"home/exact_bin not found under {repo_root}", file=sys.stderr)
        return 2

    failures = check_bin_surface(repo_root)
    if failures:
        print(f"bin surface verification failed ({len(failures)} issue(s)):", file=sys.stderr)
        for failure in failures:
            print(f"  \u2717 {failure}", file=sys.stderr)
        return 1

    print(
        f"bin surface verification passed "
        f"({len(discover_commands(repo_root))} commands, {len(discover_command_libraries(repo_root))} libraries)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
