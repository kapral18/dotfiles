#!/usr/bin/env python3
"""Focused tests for codex."""

from __future__ import annotations

import unittest

try:
    from . import bin_command_support as _support
except ImportError:  # direct execution from scripts/tests
    import bin_command_support as _support

globals().update({name: value for name, value in vars(_support).items() if not name.startswith("__")})


class TestCodexWrapper(unittest.TestCase):
    def test_local_models_inject_catalog_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            bindir = root / "bin"
            codex_home = home / ".codex"
            catalog = codex_home / "llama-cpp-model-catalog.json"
            codex_home.mkdir(parents=True)
            bindir.mkdir()
            catalog.write_text("{}\n")
            (codex_home / "work.config.toml").write_text('model_catalog_json = "old.json"\nweb_search = "disabled"\n')
            real_codex = bindir / "codex-real"
            real_codex.write_text(
                '#!/bin/sh\n[ "$1" = --profile ] || exit 2\nshifted=$2\nshift 2\n[ "$1" = --model ] || exit 3\nyq -p=toml -o=json . "$CODEX_HOME/$shifted.config.toml"\n'
            )
            real_codex.chmod(0o755)
            for model in (
                "nemotron-3.5",
                "qwen3.8-27b",
            ):
                with self.subTest(model=model):
                    result = subprocess.run(
                        [sys.executable, str(CODEX_COMMAND), "--profile", "work", "--model", model, "exec", "hi"],
                        capture_output=True,
                        text=True,
                        cwd=str(REPO),
                        env={
                            **os.environ,
                            "HOME": str(home),
                            "CODEX_HOME": str(codex_home),
                            "PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}",
                            "CODEX_REAL_BIN": str(real_codex),
                        },
                    )

                    assert result.returncode == 0
                    profile = json.loads(result.stdout)
                    self.assertEqual(profile["web_search"], "disabled")
                    self.assertEqual(profile["model_catalog_json"], str(catalog))
                    self.assertEqual(list(codex_home.glob("*.config.toml")), [codex_home / "work.config.toml"])

    def test_resolves_codex_from_path_when_real_bin_unset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            bindir = root / "bin"
            home.mkdir()
            bindir.mkdir()
            real_codex = bindir / "codex"
            real_codex.write_text("#!/usr/bin/env bash\necho REAL_CODEX_FROM_PATH\n")
            real_codex.chmod(0o755)
            clean_env = {k: v for k, v in os.environ.items() if k != "CODEX_REAL_BIN"}
            result = subprocess.run(
                [sys.executable, str(CODEX_COMMAND), "exec", "hi"],
                capture_output=True,
                text=True,
                cwd=str(REPO),
                env={
                    **clean_env,
                    "HOME": str(home),
                    "PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}",
                },
            )
            assert result.returncode == 0, result.stderr
            assert "REAL_CODEX_FROM_PATH" in result.stdout

    def test_fails_when_codex_binary_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            bindir = root / "bin"
            home.mkdir()
            bindir.mkdir()
            clean_env = {k: v for k, v in os.environ.items() if k != "CODEX_REAL_BIN"}
            result = subprocess.run(
                [sys.executable, str(CODEX_COMMAND), "exec", "hi"],
                capture_output=True,
                text=True,
                cwd=str(REPO),
                env={
                    **clean_env,
                    "HOME": str(home),
                    "PATH": "/usr/bin:/bin",
                },
            )
            assert result.returncode == 127
            assert "Error: real Codex binary not found at codex." in result.stderr


if __name__ == "__main__":
    unittest.main()
