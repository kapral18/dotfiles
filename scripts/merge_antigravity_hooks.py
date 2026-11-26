#!/usr/bin/env python3
"""Merge declared top-level hooks into Antigravity's ~/.gemini/config/hooks.json while preserving sibling keys."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

DATA_KEY = "antigravity_hooks"
# Hook names are pasted into a bash array in the chezmoi script, and the ledger splits selectors on dots.
KEY_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


def _load_config(path: Path, label: str, *, allow_empty: bool = False) -> dict:
    text = path.read_text(encoding="utf-8")
    if allow_empty and not text.strip():
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError as err:
        raise ValueError(f"{label} config is not valid JSON at line {err.lineno}, column {err.colno}") from err
    if not isinstance(data, dict):
        raise ValueError(f"{label} config root must be an object")
    return data


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True)


def _replace(target: Path, text: str, mode: int) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("Usage: merge_antigravity_hooks.py <desired_path> <target_path>")

    desired_path, target_path = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
    desired = _load_config(desired_path, "desired").get(DATA_KEY)
    if not isinstance(desired, dict) or not desired:
        raise ValueError(f"desired {DATA_KEY} must be a non-empty object")
    invalid = sorted(key for key in desired if not isinstance(key, str) or not KEY_RE.fullmatch(key))
    if invalid:
        raise ValueError(f"desired {DATA_KEY} keys must match {KEY_RE.pattern}: {', '.join(map(repr, invalid))}")
    non_objects = sorted(key for key, value in desired.items() if not isinstance(value, dict))
    if non_objects:
        raise ValueError(f"desired {DATA_KEY} entries must be objects: {', '.join(map(repr, non_objects))}")

    try:
        data = _load_config(target_path, "live", allow_empty=True)
        mode = target_path.stat().st_mode & 0o777
    except FileNotFoundError:
        data, mode = None, 0o600

    if data is not None and all(key in data and _canonical(data[key]) == _canonical(v) for key, v in desired.items()):
        return

    merged = {**(data or {}), **desired}
    _replace(target_path, json.dumps(merged, indent=2) + "\n", mode)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as err:
        sys.exit(f"Error: {err}")
