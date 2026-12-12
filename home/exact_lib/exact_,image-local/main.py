#!/usr/bin/env python3
"""Local sd-cli generate and edit for ,image-local, ,image-krea and ,image-qwen.

,image-local: Ideogram 4.6 dev. ,image-krea: Moody Krea 2 Mix V8, an uncensored Krea 2 merge.
,image-qwen: Qwen Image 2.1 uncensored Omni with its 8-step Turbo LoRA.
The launcher selects the command through SD_IMAGE_COMMAND. On-device. Not an
agent-invoked tool. General cloud generate/edit uses ``,image-openrouter``.

Usage:
    ,image-local sync
    ,image-local status
    ,image-local "a cat sitting on a windowsill"
    ,image-local -i photo.png -p "make the smaller kid wear shorts"
    ,image-krea "a cat sitting on a windowsill"
    ,image-qwen "a cat sitting on a windowsill"
    ,image-local --version
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shlex
import shutil
import subprocess
import sys
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

VERSION = "3.2.0"
SD_CLI_DEFAULT_SIZE = 512
COMPLETE_SUFFIXES = {".gguf", ".safetensors"}
KNOWN_ROLES = ("diffusion", "llm", "llm_vision", "vae", "lora")
OFFLOAD_ENV = "SD_IMAGE_OFFLOAD_TO_CPU"
COMMAND_ENV = "SD_IMAGE_COMMAND"
CIVITAI_PREFIX = "civitai:"
CIVITAI_TOKEN_PASS = "civitai/api/token"

ManifestEntry = tuple[str, str, str, str]


@dataclass(frozen=True)
class Command:
    prog: str
    model: str
    manifest: str
    roles: tuple[str, ...]
    steps: int
    cfg: float | None
    extra_args: tuple[str, ...]
    qwen_turbo: bool = False


# Untiled 1024 Wan-VAE decode is one ~120 s Metal job (trips the 40 s WindowServer watchdog) and
# 256 px tiles at 0.5 overlap mean 49 tiles (~8 min); a 4x4 grid keeps ~1.2x area from 512 to 2048 px.
VAE_TILING = ("--vae-tiling", "--vae-relative-tile-size", "4", "--vae-tile-overlap", "0.125")
QWEN_BASE_SHIFT, QWEN_MAX_SHIFT = 0.5, 0.9
QWEN_BASE_SEQ, QWEN_MAX_SEQ = 256, 8192
QWEN_LATENT_ALIGN = 32

COMMANDS = {
    command.prog: command
    for command in (
        Command(
            ",image-local",
            "Ideogram 4.6 dev",
            "models.txt",
            ("diffusion", "llm", "vae"),
            steps=4,
            cfg=None,
            extra_args=(),
        ),
        Command(
            ",image-krea",
            "Moody Krea 2 Mix V8",
            "krea.txt",
            ("diffusion", "llm", "llm_vision", "vae"),
            steps=8,
            cfg=1.0,
            extra_args=(*VAE_TILING, "--sampling-method", "euler_a", "--scheduler", "beta"),
        ),
        Command(
            ",image-qwen",
            "Qwen Image 2.1 uncensored Omni (8-step Turbo LoRA)",
            "qwen.txt",
            KNOWN_ROLES,
            steps=8,
            cfg=1.0,
            extra_args=(),
            qwen_turbo=True,
        ),
    )
}


def current_command() -> Command:
    name = os.environ.get(COMMAND_ENV, ",image-local")
    if name not in COMMANDS:
        raise SystemExit(f"error: unknown {COMMAND_ENV} {name!r}; expected one of: {', '.join(COMMANDS)}")
    return COMMANDS[name]


def models_root() -> Path:
    override = os.environ.get("SD_IMAGE_MODELS_ROOT")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".local/share/sd-image/models"


def manifest_path() -> Path:
    override = os.environ.get("SD_IMAGE_MANIFEST")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".config/sd-image" / current_command().manifest


def sd_cli_path() -> str | None:
    override = os.environ.get("SD_IMAGE_SD_CLI")
    if override:
        return override
    return shutil.which("sd-cli")


def parse_manifest(stream) -> list[ManifestEntry]:
    entries: list[ManifestEntry] = []
    seen_roles: set[str] = set()
    for raw in stream:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [part.strip() for part in line.split("|")]
        if len(parts) == 3:
            role, hf_repo, hf_file = parts
            dest = Path(hf_file).name
        elif len(parts) == 4:
            role, hf_repo, hf_file, dest = parts
        else:
            raise ValueError(f"malformed manifest line: {line!r}")
        if not role or not hf_repo or not hf_file or not dest or Path(dest).name != dest:
            raise ValueError(f"malformed manifest line: {line!r}")
        if hf_repo.startswith(CIVITAI_PREFIX) and (
            len(parts) != 4 or not hf_repo[len(CIVITAI_PREFIX) :].isdigit() or not hf_file.isdigit()
        ):
            raise ValueError(f"civitai lines are role|civitai:VERSION_ID|FILE_ID|dest: {line!r}")
        if role not in KNOWN_ROLES:
            raise ValueError(f"unknown manifest role {role!r} in line: {line!r}")
        if role in seen_roles:
            raise ValueError(f"duplicate manifest role {role!r}")
        seen_roles.add(role)
        entries.append((role, hf_repo, hf_file, dest))
    return entries


def is_model_complete(target: Path) -> bool:
    return target.is_file() and target.suffix.lower() in COMPLETE_SUFFIXES and target.stat().st_size > 0


def missing_roles(entries: list[ManifestEntry], root: Path, required: tuple[str, ...]) -> list[str]:
    present = {role for role, _repo, _file, dest in entries if is_model_complete(root / dest)}
    missing: list[str] = []
    for role in required:
        declared = any(entry[0] == role for entry in entries)
        if not declared or role not in present:
            missing.append(role)
    return missing


def resolved_paths(entries: list[ManifestEntry], root: Path) -> dict[str, Path]:
    return {role: root / dest for role, _repo, _file, dest in entries}


def download_one(hf_repo: str, hf_file: str, dest: str, root: Path) -> int:
    root.mkdir(parents=True, exist_ok=True)
    dest_path = root / dest
    staged_root: Path | None = None
    local_dir = root
    if dest != hf_file:
        staged_root = root / ".hf-download" / dest
        if staged_root.exists():
            shutil.rmtree(staged_root)
        staged_root.mkdir(parents=True, exist_ok=True)
        local_dir = staged_root
    print(f"==> hf download {hf_repo} {hf_file} -> {local_dir}", flush=True)
    cmd = ["hf", "download", hf_repo, hf_file, "--local-dir", str(local_dir)]
    try:
        try:
            result = subprocess.run(cmd, check=False)
        except FileNotFoundError:
            print("error: `hf` CLI not found on PATH (brew install hf)", file=sys.stderr)
            return 127
        if result.returncode != 0:
            print(
                f"error: hf download failed for {hf_repo}/{hf_file} (exit {result.returncode})\n"
                f"if the repo is gated, accept the license at https://huggingface.co/{hf_repo}",
                file=sys.stderr,
            )
            return result.returncode
        if dest != hf_file:
            src = local_dir / hf_file
            if not src.is_file():
                print(f"error: hf download did not produce {src}", file=sys.stderr)
                return 1
            src.replace(dest_path)
        return 0
    finally:
        if staged_root is not None:
            shutil.rmtree(staged_root, ignore_errors=True)
            parent = root / ".hf-download"
            try:
                parent.rmdir()
            except OSError:
                pass


def civitai_token() -> str | None:
    try:
        result = subprocess.run(["pass", "show", CIVITAI_TOKEN_PASS], capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return None
    token = result.stdout.split("\n", 1)[0].strip()
    return token if result.returncode == 0 and token else None


def civitai_sha256(version: str, file_id: str) -> str:
    result = subprocess.run(
        ["curl", "--silent", "--fail", f"https://civitai.com/api/v1/model-versions/{version}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise ValueError(f"curl exit {result.returncode}")
    files = json.loads(result.stdout)["files"]
    return next(entry["hashes"]["SHA256"] for entry in files if str(entry["id"]) == file_id).lower()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 24), b""):
            digest.update(chunk)
    return digest.hexdigest()


def add_comfy_quant(src: Path, dst: Path) -> bool:
    """Copy src to dst with its `_quantization_metadata` layers as `.comfy_quant` tensors.

    Mirrors ComfyUI's convert_old_quants (comfy/utils.py); sd.cpp reads int8 configs only from those tensors.
    """
    with src.open("rb") as stream:
        size = int.from_bytes(stream.read(8), "little")
        header = json.loads(stream.read(size))
        layers = json.loads(header.get("__metadata__", {}).get("_quantization_metadata", "{}")).get("layers", {})
        if not layers or any(name.endswith(".comfy_quant") for name in header):
            return False
        remaining = end = max(info["data_offsets"][1] for name, info in header.items() if name != "__metadata__")
        blobs = []
        for layer, config in layers.items():
            blob = json.dumps(config).encode()
            header[f"{layer}.comfy_quant"] = {
                "dtype": "U8",
                "shape": [len(blob)],
                "data_offsets": [end, end + len(blob)],
            }
            end += len(blob)
            blobs.append(blob)
        encoded = json.dumps(header, separators=(",", ":")).encode()
        encoded += b" " * (-len(encoded) % 8)
        with dst.open("wb") as out:
            out.write(len(encoded).to_bytes(8, "little") + encoded)
            while remaining:
                chunk = stream.read(min(remaining, 1 << 24))
                if not chunk:
                    raise ValueError(f"{src} ends before its last tensor")
                out.write(chunk)
                remaining -= len(chunk)
            out.write(b"".join(blobs))
    return True


def download_civitai(version: str, file_id: str, dest: str, root: Path) -> int:
    token = civitai_token()
    if token is None:
        print(
            f"error: no Civitai API token in pass at {CIVITAI_TOKEN_PASS} (create one at https://civitai.com/user/account)",
            file=sys.stderr,
        )
        return 1
    try:
        expected = civitai_sha256(version, file_id)
    except (ValueError, KeyError, StopIteration) as exc:
        print(f"error: cannot read the SHA256 of civitai file {version}/{file_id}: {exc}", file=sys.stderr)
        return 1
    probe = subprocess.run(
        ["curl", "--silent", "--fail", "--output", "/dev/null", "--write-out", "%{redirect_url}", "--config", "-"]
        + [f"https://civitai.com/api/download/models/{version}?fileId={file_id}"],
        input=f'header = "Authorization: Bearer {token}"\n',
        capture_output=True,
        text=True,
        check=False,
    )
    signed = probe.stdout.strip()
    if probe.returncode != 0 or not signed:
        print(
            f"error: civitai refused {version}/{file_id} (curl exit {probe.returncode}); check the token",
            file=sys.stderr,
        )
        return 1
    if urllib.parse.urlsplit(signed).hostname == "civitai.com":
        print(f"error: civitai serves {version}/{file_id} only on its site (early access or paid)", file=sys.stderr)
        return 1
    root.mkdir(parents=True, exist_ok=True)
    part = root / f"{dest}.part"
    print(f"==> civitai download {version}/{file_id} -> {root / dest}", flush=True)
    result = subprocess.run(
        ["curl", "--fail", "--location", "--max-time", "0", "--continue-at", "-", "--output", str(part), signed],
        check=False,
    )
    resumable = result.returncode != 0 and (result.returncode != 22 or not part.is_file())
    if resumable or file_sha256(part) != expected:
        if result.returncode != 0:
            print(
                f"error: civitai download failed (curl exit {result.returncode}); rerun sync to resume", file=sys.stderr
            )
            return result.returncode
        part.unlink()
        print(f"error: civitai file {version}/{file_id} does not match its SHA256", file=sys.stderr)
        return 1
    staged = root / f"{dest}.tmp"
    try:
        if add_comfy_quant(part, staged):
            part.unlink()
            part = staged
    except (OSError, ValueError) as exc:
        staged.unlink(missing_ok=True)
        print(f"error: cannot add .comfy_quant tensors to {part}: {exc}", file=sys.stderr)
        return 1
    part.replace(root / dest)
    return 0


def use_offload_to_cpu() -> bool:
    raw = os.environ.get(OFFLOAD_ENV)
    if raw is None:
        return True
    return raw.strip().lower() not in {"0", "false", "no", "off"}


def _append_accel_flags(argv: list[str], *, offload: bool) -> None:
    argv.append("--diffusion-fa")
    if offload:
        argv.append("--offload-to-cpu")
    argv.append("-v")


def build_argv(
    *,
    sd_cli: str,
    paths: dict[str, Path],
    prompt: str,
    output: Path,
    refs: list[Path],
    width: int | None,
    height: int | None,
    steps: int | None,
    cfg: float | None,
    seed: int | None,
    offload: bool,
    extra_args: tuple[str, ...],
) -> list[str]:
    lora = paths.get("lora")
    if lora is not None:
        prompt = f"{prompt}<lora:{lora.stem}:1>"
    argv = [
        sd_cli,
        "--diffusion-model",
        str(paths["diffusion"]),
        "--vae",
        str(paths["vae"]),
        "--llm",
        str(paths["llm"]),
        *(["--llm_vision", str(paths["llm_vision"])] if "llm_vision" in paths else []),
        *(["--lora-model-dir", str(lora.parent)] if lora is not None else []),
        "-p",
        prompt,
        "-o",
        str(output),
    ]
    if width is not None and height is not None:
        argv.extend(["-W", str(width), "-H", str(height)])
    _append_accel_flags(argv, offload=offload)
    argv.extend(extra_args)
    for ref in refs:
        argv.extend(["-r", str(ref)])
    return _append_sample_flags(argv, steps=steps, cfg=cfg, seed=seed)


def _append_sample_flags(argv: list[str], *, steps: int | None, cfg: float | None, seed: int | None) -> list[str]:
    if steps is not None:
        argv.extend(["--steps", str(steps)])
    if cfg is not None:
        argv.extend(["--cfg-scale", str(cfg)])
    if seed is not None:
        argv.extend(["--seed", str(seed)])
    return argv


def load_manifest() -> list[ManifestEntry]:
    path = manifest_path()
    if not path.is_file():
        raise FileNotFoundError(
            f"error: image manifest not found at {path}\n"
            f"deploy it with: chezmoi apply --no-tty ~/.config/sd-image/{current_command().manifest}"
        )
    return parse_manifest(path.read_text(encoding="utf-8").splitlines())


def cmd_sync() -> int:
    try:
        entries = load_manifest()
    except (FileNotFoundError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    root = models_root()
    pending = [
        (hf_repo, hf_file, dest) for _role, hf_repo, hf_file, dest in entries if not is_model_complete(root / dest)
    ]
    if not pending:
        print(f"All {current_command().prog} weights already present; nothing to download.")
        return 0
    if any(not hf_repo.startswith(CIVITAI_PREFIX) for hf_repo, _file, _dest in pending) and shutil.which("hf") is None:
        print("error: `hf` CLI not found on PATH (brew install hf)", file=sys.stderr)
        return 127
    failures = 0
    for hf_repo, hf_file, dest in pending:
        if hf_repo.startswith(CIVITAI_PREFIX):
            code = download_civitai(hf_repo[len(CIVITAI_PREFIX) :], hf_file, dest, root)
        else:
            code = download_one(hf_repo, hf_file, dest, root)
        if code != 0:
            failures += 1
    if failures:
        print(f"Completed with {failures} failure(s).", file=sys.stderr)
        return 1
    print(f"All {current_command().prog} weights synced.")
    return 0


def cmd_status() -> int:
    sd_cli = sd_cli_path()
    print(f"sd-cli: {sd_cli or 'MISSING (chezmoi apply installs the zip_opt wrapper)'}")
    try:
        entries = load_manifest()
    except (FileNotFoundError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    root = models_root()
    print(f"models root: {root}")
    print(f"manifest: {manifest_path()}")
    for role, hf_repo, hf_file, dest in entries:
        target = root / dest
        state = "present" if is_model_complete(target) else "MISSING"
        print(f"{role}: {state}  {target}  ({hf_repo}/{hf_file})")
    missing = missing_roles(entries, root, current_command().roles)
    if missing:
        print(f"missing roles: {', '.join(missing)}")
        print(f"run: {current_command().prog} sync")
        return 1
    return 0


def _unused(path: Path) -> Path:
    """`path`, or `stem-N.ext` when a derived default would overwrite an earlier result."""
    candidate, n = path, 1
    while candidate.exists():
        candidate = path.with_name(f"{path.stem}-{n}{path.suffix}")
        n += 1
    return candidate


def default_gen_output(prompt: str) -> Path:
    slug = "".join(char if char.isalnum() else "-" for char in prompt.lower())
    slug = "-".join(filter(None, slug.split("-")))[:50] or "image"
    return _unused(Path(f"{slug}.png").resolve())


def default_edit_output(images: list[Path]) -> Path:
    return _unused(Path(f"{images[0].stem}-edit.png").resolve())


def require_runtime(required: tuple[str, ...]) -> tuple[str, list[ManifestEntry], Path] | int:
    sd_cli = sd_cli_path()
    if not sd_cli:
        print("error: sd-cli not found on PATH\ninstall it with: chezmoi apply", file=sys.stderr)
        return 127
    try:
        entries = load_manifest()
    except (FileNotFoundError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    root = models_root()
    missing = missing_roles(entries, root, required)
    if missing:
        prog = current_command().prog
        print(f"error: missing {prog} weights: {', '.join(missing)}\nrun: {prog} sync", file=sys.stderr)
        return 1
    return sd_cli, entries, root


def run_sd_cli(argv: list[str], output: Path, dry_run: bool) -> int:
    if dry_run:
        print(shlex.join(argv))
        return 0
    before = output.stat().st_mtime_ns if output.is_file() else None
    result = subprocess.run(argv, stdout=sys.stderr, check=False)
    if result.returncode != 0:
        return result.returncode
    if not output.is_file() or output.stat().st_mtime_ns == before:
        print(f"error: sd-cli exited 0 but did not write {output}", file=sys.stderr)
        return 1
    print(output)
    return 0


def image_size(path: Path) -> tuple[int, int]:
    result = subprocess.run(
        ["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)], capture_output=True, text=True, check=False
    )
    found = dict(line.split(":", 1) for line in result.stdout.splitlines() if ":" in line)
    try:
        return int(found["  pixelWidth"]), int(found["  pixelHeight"])
    except (KeyError, ValueError):
        raise SystemExit(f"error: cannot read the size of {path}") from None


def qwen_turbo_args(steps: int, width: int, height: int) -> list[str]:
    """Qwen Image 2.1 FlowMatch sigmas without shift_terminal, plus VAE tiling above 512x512.

    chatrlabs' Turbo LoRA was distilled on this schedule; sd.cpp (runtime/denoiser.hpp FluxScheduler) forces
    shift_terminal=0.02 for the model. The chatrlabs card warns that tiled decoding of this VAE streaks, so tiling is kept
    to large outputs.
    """
    tokens = math.ceil(width / QWEN_LATENT_ALIGN) * 2 * math.ceil(height / QWEN_LATENT_ALIGN) * 2
    mu = QWEN_BASE_SHIFT + (QWEN_MAX_SHIFT - QWEN_BASE_SHIFT) * (tokens - QWEN_BASE_SEQ) / (
        QWEN_MAX_SEQ - QWEN_BASE_SEQ
    )
    sigmas = [math.exp(mu) / (math.exp(mu) + 1 / (1 - i / steps) - 1) for i in range(steps)] + [0.0]
    tiling = list(VAE_TILING) if width * height > SD_CLI_DEFAULT_SIZE**2 else []
    return [*tiling, "--sigmas", ",".join(f"{sigma:.6f}" for sigma in sigmas)]


def cmd_run(args: argparse.Namespace, prompt: str) -> int:
    command = current_command()
    prepared = require_runtime(command.roles)
    if isinstance(prepared, int):
        return prepared
    sd_cli, entries, root = prepared
    images = [Path(image).expanduser().resolve() for image in args.images or []]
    for image in images:
        if not image.is_file():
            print(f"error: input image not found: {image}", file=sys.stderr)
            return 1
    if args.output:
        output = Path(args.output).expanduser().resolve()
    else:
        output = default_edit_output(images) if images else default_gen_output(prompt)
    output.parent.mkdir(parents=True, exist_ok=True)
    steps = command.steps if args.steps is None else args.steps
    extra_args = list(command.extra_args)
    if command.qwen_turbo:
        if args.width is not None:
            size = (args.width, args.height)
        elif images:
            size = image_size(images[0])
        else:
            size = (SD_CLI_DEFAULT_SIZE, SD_CLI_DEFAULT_SIZE)
        extra_args += qwen_turbo_args(steps, *size)
    argv = build_argv(
        sd_cli=sd_cli,
        paths=resolved_paths(entries, root),
        prompt=prompt,
        output=output,
        refs=images,
        width=args.width,
        height=args.height,
        steps=steps,
        cfg=command.cfg if args.cfg is None else args.cfg,
        seed=args.seed,
        offload=use_offload_to_cpu(),
        extra_args=tuple(extra_args),
    )
    return run_sd_cli(argv, output, args.dry_run)


def build_parser() -> argparse.ArgumentParser:
    command = current_command()
    parser = argparse.ArgumentParser(
        prog=command.prog,
        description=f"Local {command.model} generate and edit via sd-cli.",
        epilog="Subcommands: sync (download missing weights), status. Default is generate. -i edits. Not an agent skill.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    parser.add_argument("prompt", nargs="?", help="generate or edit instruction")
    parser.add_argument(
        "-i", "--image", action="append", dest="images", metavar="IMAGE", help="input image (edit; repeatable)"
    )
    parser.add_argument(
        "-p", "--prompt", dest="prompt_flag", metavar="PROMPT", help="instruction (overrides the positional prompt)"
    )
    parser.add_argument("-o", "--output", help="output path")
    parser.add_argument(
        "--width",
        type=int,
        default=None,
        help=f"generate canvas width (omit for sd-cli default {SD_CLI_DEFAULT_SIZE}; edit follows the input image)",
    )
    parser.add_argument(
        "--height",
        type=int,
        default=None,
        help=f"generate canvas height (omit for sd-cli default {SD_CLI_DEFAULT_SIZE}; edit follows the input image)",
    )
    parser.add_argument("--steps", type=int, default=None, help=f"diffusion steps (default: {command.steps})")
    cfg_default = "sd-cli default, 1 for Ideogram 4.6" if command.cfg is None else command.cfg
    parser.add_argument("--cfg", type=float, default=None, help=f"CFG scale (default: {cfg_default})")
    parser.add_argument("--seed", type=int, default=None, help="optional RNG seed")
    parser.add_argument("--dry-run", action="store_true", help="print sd-cli argv and exit")
    return parser


def resolved_prompt(args: argparse.Namespace) -> str:
    if args.prompt_flag:
        return args.prompt_flag
    return args.prompt or ""


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw and raw[0] == "sync":
        if raw[1:]:
            print("error: sync takes no arguments", file=sys.stderr)
            return 2
        return cmd_sync()
    if raw and raw[0] == "status":
        if raw[1:]:
            print("error: status takes no arguments", file=sys.stderr)
            return 2
        return cmd_status()
    parser = build_parser()
    args = parser.parse_args(raw)
    prompt = resolved_prompt(args).strip()
    if not prompt:
        parser.error("prompt required (positional or -p/--prompt); or use sync/status")
    if (args.width is None) != (args.height is None):
        parser.error("--width and --height must be passed together")
    if args.images:
        if args.width is not None or args.height is not None:
            parser.error("edit follows the input image size; do not pass --width/--height")
    return cmd_run(args, prompt)


if __name__ == "__main__":
    raise SystemExit(main())
