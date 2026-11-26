from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _test_support import REPO

CLI = REPO / "home" / "exact_lib" / "exact_,nano-banana" / "main.py"

# Mirrors a real `agy -p --output-format json` run: the image tool writes a JPG into
# ~/.gemini/antigravity-cli/brain/<conversation_id>/.
FAKE_AGY = """#!/bin/sh
[ -n "$FAKE_AGY_LOG" ] && printf '%s\n' "$PWD" > "$FAKE_AGY_LOG" && ls -1 "$PWD" >> "$FAKE_AGY_LOG"
agy_home="$HOME/.gemini/antigravity-cli"
cid="${FAKE_CID:-conv-1}"
brain="$agy_home/brain/conv-1"
mkdir -p "$brain"
[ -n "$FAKE_NO_IMAGE" ] || printf 'JPEGBYTES' > "$brain/fox_1.jpg"
printf '{"conversation_id":"%s","status":"SUCCESS","response":"done"}\n' "$cid"
"""

FAKE_MAGICK = """#!/bin/sh
printf '%s\n' "$@" > "$FAKE_MAGICK_LOG"
out=""
for arg in "$@"; do
  out="$arg"
done
printf 'STRIPPEDPNG' > "$out"
"""


class NanoBananaTests(unittest.TestCase):
    """WHEN ,nano-banana runs one agy turn."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bindir = self.root / "bin"
        self.bindir.mkdir()
        agy = self.bindir / "agy"
        agy.write_text(FAKE_AGY)
        agy.chmod(0o755)
        self.work = self.root / "work"
        self.work.mkdir()
        self.env = {**os.environ, "HOME": str(self.root), "PATH": f"{self.bindir}:{os.environ['PATH']}"}

    def run_cli(self, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI), *args],
            cwd=self.work,
            env={**self.env, **env},
            capture_output=True,
            text=True,
            check=False,
        )

    def test_SHOULD_copy_the_image_out_and_print_only_its_path(self) -> None:
        result = self.run_cli("a red fox")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "a-red-fox.jpg\n")
        self.assertEqual((self.work / "a-red-fox.jpg").read_bytes(), b"JPEGBYTES")

    def test_SHOULD_strip_input_metadata_into_the_workspace_before_running_agy(self) -> None:
        magick = self.bindir / "magick"
        magick.write_text(FAKE_MAGICK)
        magick.chmod(0o755)
        photo = self.work / "photo.png"
        photo.write_bytes(b"RAW")
        magick_log = self.root / "magick.log"
        agy_log = self.root / "agy.log"

        result = self.run_cli(
            "make it sunset",
            "-i",
            str(photo),
            "-o",
            "out.jpg",
            FAKE_MAGICK_LOG=str(magick_log),
            FAKE_AGY_LOG=str(agy_log),
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        magick_args = magick_log.read_text().splitlines()
        self.assertEqual(magick_args[0], f"{photo.resolve()}[0]")
        self.assertIn("-auto-orient", magick_args)
        self.assertIn("-strip", magick_args)
        self.assertIn("input-1.png", agy_log.read_text().splitlines()[1:])

    def test_SHOULD_reject_invalid_inputs_and_outputs_before_invoking_agy(self) -> None:
        magick = self.bindir / "magick"
        magick.write_text(FAKE_MAGICK)
        magick.chmod(0o755)
        agy_log = self.root / "agy.log"
        gif = self.work / "anim.gif"
        gif.write_bytes(b"GIF89a")
        cases = (
            ("empty output", ("a red fox", "-o", ""), "output must be a file path"),
            ("trailing slash output", ("a red fox", "-o", "missing-dir/"), "output must be a file path"),
            ("unsupported input", ("edit", "-i", str(gif)), "unsupported input type"),
        )
        for label, argv, expected_error in cases:
            with self.subTest(label=label):
                agy_log.unlink(missing_ok=True)
                result = self.run_cli(*argv, FAKE_AGY_LOG=str(agy_log))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected_error, result.stderr)
                self.assertFalse(agy_log.exists())

    def test_SHOULD_fail_without_writing_when_agy_produced_no_image(self) -> None:
        result = self.run_cli("a red fox", "-o", "out.jpg", FAKE_NO_IMAGE="1")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("agy produced no image", result.stderr)
        self.assertFalse((self.work / "out.jpg").exists())

    def test_SHOULD_refuse_a_conversation_id_that_escapes_the_agy_history(self) -> None:
        planted = self.root / ".gemini" / "planted.jpg"
        planted.parent.mkdir(parents=True)
        planted.write_bytes(b"NOT-THIS-RUN")

        result = self.run_cli("a red fox", "-o", "out.jpg", FAKE_CID="../..")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no usable conversation_id", result.stderr)
        self.assertFalse((self.work / "out.jpg").exists())


if __name__ == "__main__":
    unittest.main()
