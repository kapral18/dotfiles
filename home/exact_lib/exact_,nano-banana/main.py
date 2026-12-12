#!/usr/bin/env python3
"""Generate or edit a Nano Banana raster image through the Antigravity CLI (`agy`).

Runs one headless `agy -p` turn on the signed-in Google account, so the Google AI plan pays for it.
agy runs under a throwaway HOME whose only entry is a Library/Keychains symlink (the keychain holding
the sign-in), so none of the user's ~/.gemini config (hooks, rules, skills, MCP, plugins, settings) or
~/.agents skills load, and no conversation stays in Antigravity's history.

Usage:
    ,nano-banana "a cat astronaut, watercolor"
    ,nano-banana "make the sky sunset" -i photo.png
    ,nano-banana "put the logo on the shirt" -i person.png -i logo.png -o out.jpg
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "3.0.0"
TIMEOUT_S = 540
ID_RE = re.compile(r"[A-Za-z0-9_-]+")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
INPUT_SUFFIXES = IMAGE_SUFFIXES | {".heic", ".heif"}


def agent_prompt(prompt: str, inputs: list[str], aspect_ratio: str | None) -> str:
    lines = [f"Use your generative image tool to produce one image: {prompt}"]
    if inputs:
        lines.append(
            "Use these images in the current directory as references or as the image to edit: " + ", ".join(inputs)
        )
    if aspect_ratio:
        lines.append(f"Aspect ratio: {aspect_ratio}.")
    lines.append(
        "Call the image tool exactly once and accept its first result: do not review, critique, retry, or refine it, "
        "and tell any image subagent the same. Do not run commands or write files yourself. "
        "Reply with only the absolute path of the generated image."
    )
    return "\n".join(lines)


def stage_inputs(paths: list[Path], workspace: Path) -> list[str]:
    """Copies without EXIF/GPS metadata into the agent workspace, so uploads never carry it."""
    magick = shutil.which("magick") if paths else None
    if paths and not magick:
        sys.exit("ERROR: ImageMagick (magick) is required to strip input metadata before upload")
    names = []
    for n, path in enumerate(paths, 1):
        if not path.is_file():
            sys.exit(f"ERROR: input not found: {path}")
        if path.suffix.lower() not in INPUT_SUFFIXES:
            sys.exit(f"ERROR: unsupported input type for {path} (need png/jpeg/webp/heic/heif)")
        name = f"input-{n}.png"
        result = subprocess.run(
            [magick, f"{path.resolve()}[0]", "-auto-orient", "-strip", str(workspace / name)],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or str(result.returncode)).strip()
            sys.exit(f"ERROR: stripping metadata from {path} failed: {detail}")
        names.append(name)
    return names


def run_agy(text: str, home: Path, workspace: Path) -> dict:
    if not shutil.which("agy"):
        sys.exit("ERROR: agy not found; install the antigravity-cli cask and sign in once with `agy`")
    cmd = [
        "agy",
        "-p",
        text,
        "--model",
        "gemini-4-hydrogen-low",
        "--sandbox",
        "--output-format",
        "json",
        "--print-timeout",
        f"{TIMEOUT_S}s",
    ]
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GEMINI_", "ANTIGRAVITY_", "AGY_"))}
    env["HOME"] = str(home)
    try:
        result = subprocess.run(
            cmd, cwd=workspace, env=env, check=False, capture_output=True, text=True, timeout=TIMEOUT_S + 30
        )
    except subprocess.TimeoutExpired:
        sys.exit(f"ERROR: agy did not finish within {TIMEOUT_S + 30}s")
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        detail = (result.stderr or result.stdout).strip()[-500:]
        sys.exit(f"ERROR: agy failed (exit {result.returncode}): {detail}")
    cid = data.get("conversation_id") if isinstance(data, dict) else None
    if not isinstance(cid, str) or not ID_RE.fullmatch(cid):
        sys.exit(f"ERROR: agy returned no usable conversation_id: {result.stdout.strip()[:300]}")
    return data


def generated_image(home: Path, conversation_id: str) -> Path | None:
    brain = home / ".gemini" / "antigravity-cli" / "brain" / conversation_id
    images = [p for p in brain.glob("*") if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES]
    return max(images, key=lambda p: p.stat().st_mtime) if images else None


def _unused(name: str) -> str:
    """`name`, or `stem-N.ext` when a derived default would overwrite an earlier result."""
    path = Path(name)
    n = 1
    while path.exists():
        path = Path(f"{Path(name).stem}-{n}{Path(name).suffix}")
        n += 1
    return str(path)


def _default_output(prompt: str, suffix: str) -> str:
    slug = "".join(c if c.isalnum() else "-" for c in prompt.lower())
    slug = "-".join(filter(None, slug.split("-")))[:50] or "nano-banana"
    return slug + suffix


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog=",nano-banana",
        description="Generate or edit a Nano Banana raster image through Antigravity (agy).",
        epilog="Prompt and inputs go to Google under the agy sign-in. Needs one interactive `agy` sign-in first. "
        "Without -o the image is written to the current directory.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    parser.add_argument("prompt", help="text instruction for generate, edit, compose, or inpaint")
    parser.add_argument("-o", "--output", help="output file path (default: derived from the prompt)")
    parser.add_argument(
        "-i", "--input", action="append", default=[], metavar="IMAGE", help="local reference/edit image (repeatable)"
    )
    parser.add_argument("-a", "--aspect-ratio", help="aspect ratio requested in the prompt, e.g. 16:9")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    output: Path | None = None
    if args.output is not None:
        if not args.output or args.output.endswith(os.sep):
            sys.exit(f"ERROR: output must be a file path in an existing directory: {args.output}")
        output = Path(args.output).expanduser()
        if output.is_dir() or not output.resolve().parent.is_dir():
            sys.exit(f"ERROR: output must be a file path in an existing directory: {output}")
    with tempfile.TemporaryDirectory(prefix="nano-banana-") as tmp:
        home = Path(tmp) / "home"
        workspace = Path(tmp) / "workspace"
        home.mkdir()
        workspace.mkdir()
        (home / "Library").mkdir()
        (home / "Library" / "Keychains").symlink_to(Path.home() / "Library" / "Keychains")
        names = stage_inputs([Path(p).expanduser() for p in args.input], workspace)
        data = run_agy(agent_prompt(args.prompt, names, args.aspect_ratio), home, workspace)
        image = generated_image(home, data["conversation_id"])
        if image is None:
            reply = str(data.get("response", "")).strip()[:300]
            sys.exit(f"ERROR: agy produced no image (status={data.get('status')}): {reply}")
        output = output or Path(_unused(_default_output(args.prompt, image.suffix.lower())))
        shutil.copyfile(image, output)
    print(output.resolve())


if __name__ == "__main__":
    main()
