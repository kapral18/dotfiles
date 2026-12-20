#!/usr/bin/env python3
"""Launch Codex with a per-invocation provider or local model catalog."""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_REAL_CODEX = "codex"
LOCAL_MODELS = {
    "nemotron-3.5",
    "qwen3.8-27b",
    "qwen3.8-27b-uncensored",
}


def _uses_llama_cpp_model(argv: list[str]) -> bool:
    previous = ""
    for arg in argv:
        if arg == "--":
            break
        if arg.startswith("-m") and arg[2:].lstrip("=") in LOCAL_MODELS:
            return True
        if previous in {"-m", "--model"} and arg in LOCAL_MODELS:
            return True
        if arg.startswith("--model=") and arg.split("=", 1)[1] in LOCAL_MODELS:
            return True
        previous = arg
    return False


def main(argv: list[str]) -> int:
    configured_codex = os.environ.get("CODEX_REAL_BIN", DEFAULT_REAL_CODEX)
    real_codex = shutil.which(configured_codex)
    if real_codex is None:
        print(f"Error: real Codex binary not found at {configured_codex}.", file=sys.stderr)
        return 127

    profile = _profile(argv)
    if not profile:
        os.execv(real_codex, [real_codex, *argv])

    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    profile = _merge_selected_profile(argv, home, profile)
    child = None
    pending = []

    def forward(signum: int, _frame: object) -> None:
        if child is None:
            pending.append(signum)
        else:
            child.send_signal(signum)

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        if signal.getsignal(sig) != signal.SIG_IGN:
            signal.signal(sig, forward)
    with tempfile.NamedTemporaryFile(mode="w", dir=home, prefix="route_", suffix=".config.toml") as config:
        config.write(profile)
        config.flush()
        name = Path(config.name).name.removesuffix(".config.toml")
        with subprocess.Popen([real_codex, "--profile", name, *argv]) as child:
            for sig in pending:
                child.send_signal(sig)
            status = child.wait()
            return status if status >= 0 else 128 - status


def _merge_selected_profile(argv: list[str], home: Path, route: str) -> str:
    for index, arg in enumerate(argv):
        if arg == "--":
            break
        if arg in ("-p", "--profile"):
            if index + 1 == len(argv) or argv[index + 1].startswith("-"):
                raise SystemExit("Expected a Codex profile name")
            name = argv[index + 1]
            del argv[index : index + 2]
        elif arg.startswith(("--profile=", "-p")):
            name = arg.split("=", 1)[1] if arg.startswith(("--profile=", "-p=")) else arg[2:]
            del argv[index]
        else:
            continue
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
            raise SystemExit("Invalid Codex profile name")
        selected = home / f"{name}.config.toml"
        if not selected.exists():
            return route
        return subprocess.check_output(
            [
                "chezmoi",
                "execute-template",
                "--with-stdin",
                "{{ $t := fromJson .chezmoi.stdin }}{{ mergeOverwrite (fromToml (index $t 0)) (fromToml (index $t 1)) | toToml }}",
            ],
            input=json.dumps([selected.read_text(), route]),
            text=True,
        )
    return route


def _profile(argv: list[str]) -> str:
    router_catalog = os.environ.pop("CODEX_WRAPPER_OPENROUTER_CATALOG", None)
    if router_catalog:
        return f"""model_catalog_json = {json.dumps(router_catalog, ensure_ascii=False)}
model_provider = "openrouter"
model_context_window = 9223372036854775807
model_auto_compact_token_limit = 9223372036854775807

[model_providers.openrouter]
name = "OpenRouter"
base_url = "https://openrouter.ai/api/v1"
env_key = "OPENROUTER_API_KEY"
wire_api = "responses"
"""

    profile = ""
    catalog = Path(os.environ.get("CODEX_LLAMA_CPP_MODEL_CATALOG", Path.home() / ".codex/llama-cpp-model-catalog.json"))
    if _uses_llama_cpp_model(argv) and catalog.is_file():
        profile = f"model_catalog_json = {json.dumps(str(catalog.absolute()), ensure_ascii=False)}\n"
    if os.environ.pop("CODEX_WRAPPER_LLAMA", None):
        host = os.environ.get("LLAMA_CPP_HOST") or "127.0.0.1"
        port = os.environ.get("LLAMA_CPP_PORT") or "8080"
        url = f"http://{host}:{port}/v1"
        profile += f"""model_provider = "llama-cpp"

[model_providers.llama-cpp]
name = "llama.cpp"
base_url = {json.dumps(url, ensure_ascii=False)}
"""
    return profile


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
