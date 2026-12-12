from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _test_support import REPO, load_module

CLI = REPO / "home" / "exact_lib" / "exact_,image-local" / "main.py"


MOD = load_module("sd_image_local_under_test", CLI)
LOCAL_ROLES = MOD.COMMANDS[",image-local"].roles

SAMPLE_MANIFEST = """\
# comment
diffusion|leejet/Ideogram-4.6-dev-GGUF|ideogram_4.6-Q8_0.gguf
llm|unsloth/Qwen3-VL-8B-Instruct-GGUF|Qwen3-VL-8B-Instruct-Q4_K_M.gguf
vae|Comfy-Org/flux2-dev|split_files/vae/flux2-vae.safetensors|flux2_ae.safetensors
"""


def _fake_png(width: int, height: int) -> bytes:
    import struct

    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", width, height) + b"\x00" * 20


def _touch_roles(root: Path, entries: list, roles: tuple[str, ...]) -> None:
    for role, _repo, _hf, dest in entries:
        if role in roles:
            (root / dest).write_bytes(b"x")


def _env(root: Path, *, offload: bool | None = None) -> dict[str, str]:
    env = {
        **os.environ,
        "SD_IMAGE_MANIFEST": str(root / "models.txt"),
        "SD_IMAGE_MODELS_ROOT": str(root),
        "SD_IMAGE_SD_CLI": "/usr/bin/true",
    }
    if offload is None:
        env.pop("SD_IMAGE_OFFLOAD_TO_CPU", None)
    else:
        env["SD_IMAGE_OFFLOAD_TO_CPU"] = "1" if offload else "0"
    return env


class TestParseManifest(unittest.TestCase):
    """WHEN an sd-image manifest is parsed."""

    def test_it_should_parse_every_deployed_manifest(self) -> None:
        for command in MOD.COMMANDS.values():
            with self.subTest(command=command.prog):
                path = REPO / "home" / "dot_config" / "sd-image" / f"readonly_{command.manifest}"
                entries = MOD.parse_manifest(path.read_text(encoding="utf-8").splitlines())
                self.assertEqual([entry[0] for entry in entries], list(command.roles))
                self.assertTrue(all(entry[3].endswith((".gguf", ".safetensors")) for entry in entries))

    def test_it_should_keep_role_repo_file_and_optional_dest(self) -> None:
        entries = MOD.parse_manifest(io.StringIO(SAMPLE_MANIFEST))
        self.assertEqual([entry[0] for entry in entries], list(LOCAL_ROLES))
        self.assertEqual(entries[0][3], "ideogram_4.6-Q8_0.gguf")
        self.assertEqual(entries[2][3], "flux2_ae.safetensors")

    def test_it_should_reject_unknown_and_duplicate_roles(self) -> None:
        with self.assertRaises(ValueError):
            MOD.parse_manifest(io.StringIO("clip|owner/repo|file.gguf\n"))
        with self.assertRaises(ValueError):
            MOD.parse_manifest(io.StringIO("klein|leejet/FLUX.2-klein-9B-GGUF|flux-2-klein-9b-Q8_0.gguf\n"))
        with self.assertRaises(ValueError):
            MOD.parse_manifest(io.StringIO("vae|a/b|one.safetensors\nvae|a/b|two.safetensors\n"))


class TestMissingRoles(unittest.TestCase):
    """WHEN required weights are missing on disk."""

    def test_it_should_name_missing_roles_and_mention_sync(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = MOD.parse_manifest(io.StringIO(SAMPLE_MANIFEST))
            (root / "models.txt").write_text(SAMPLE_MANIFEST, encoding="utf-8")
            self.assertEqual(MOD.missing_roles(entries, root, LOCAL_ROLES), list(LOCAL_ROLES))
            stderr = io.StringIO()
            with mock.patch.dict(os.environ, _env(root), clear=True), mock.patch.object(sys, "stderr", stderr):
                code = MOD.main(["a cat sitting on a windowsill"])
            self.assertEqual(code, 1)
            self.assertIn(",image-local sync", stderr.getvalue())
            self.assertIn("diffusion", stderr.getvalue())


class TestOffloadToCpu(unittest.TestCase):
    """WHEN SD_IMAGE_OFFLOAD_TO_CPU selects sd-cli --offload-to-cpu."""

    def test_it_should_keep_offload_when_the_env_is_unset(self) -> None:
        env = {key: value for key, value in os.environ.items() if key != MOD.OFFLOAD_ENV}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertTrue(MOD.use_offload_to_cpu())

    def test_it_should_follow_the_offload_env_switch(self) -> None:
        with mock.patch.dict(os.environ, {MOD.OFFLOAD_ENV: "0"}, clear=False):
            self.assertFalse(MOD.use_offload_to_cpu())
        with mock.patch.dict(os.environ, {MOD.OFFLOAD_ENV: "1"}, clear=False):
            self.assertTrue(MOD.use_offload_to_cpu())


class TestMissingSdCli(unittest.TestCase):
    """WHEN sd-cli is not on PATH."""

    def test_it_should_tell_the_user_to_chezmoi_apply(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "models.txt").write_text(SAMPLE_MANIFEST, encoding="utf-8")
            env = {
                "SD_IMAGE_MANIFEST": str(root / "models.txt"),
                "SD_IMAGE_MODELS_ROOT": str(root),
                "PATH": "/nonexistent",
            }
            stderr = io.StringIO()
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "stderr", stderr):
                code = MOD.main(["a cat"])
            self.assertEqual(code, 127)
            self.assertIn("chezmoi apply", stderr.getvalue())


class TestGenerateThroughMain(unittest.TestCase):
    """WHEN a positional prompt with no -i selects generate."""

    def test_it_should_default_to_four_steps_and_leave_cfg_to_sd_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = MOD.parse_manifest(io.StringIO(SAMPLE_MANIFEST))
            (root / "models.txt").write_text(SAMPLE_MANIFEST, encoding="utf-8")
            _touch_roles(root, entries, LOCAL_ROLES)
            stdout = io.StringIO()
            with (
                mock.patch.dict(os.environ, _env(root, offload=False), clear=True),
                mock.patch.object(sys, "stdout", stdout),
            ):
                code = MOD.main(["a cat sitting on a windowsill", "--dry-run"])
            self.assertEqual(code, 0)
            printed = stdout.getvalue()
            self.assertIn("a cat sitting on a windowsill", printed)
            self.assertIn("--diffusion-model " + str(root / "ideogram_4.6-Q8_0.gguf"), printed)
            self.assertIn("--llm " + str(root / "Qwen3-VL-8B-Instruct-Q4_K_M.gguf"), printed)
            self.assertNotIn(" -W ", f" {printed} ")
            self.assertNotIn(" -r ", f" {printed} ")
            self.assertIn("--steps 4", printed)
            self.assertNotIn("--cfg-scale", printed)
            self.assertNotIn("--offload-to-cpu", printed)

    def test_it_should_pass_canvas_when_both_width_and_height_are_set(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = MOD.parse_manifest(io.StringIO(SAMPLE_MANIFEST))
            (root / "models.txt").write_text(SAMPLE_MANIFEST, encoding="utf-8")
            _touch_roles(root, entries, LOCAL_ROLES)
            stdout = io.StringIO()
            with (
                mock.patch.dict(os.environ, _env(root, offload=False), clear=True),
                mock.patch.object(sys, "stdout", stdout),
            ):
                code = MOD.main(["a cat sitting on a windowsill", "--width", "1024", "--height", "1024", "--dry-run"])
            self.assertEqual(code, 0)
            printed = stdout.getvalue()
            self.assertIn("-W 1024", printed)
            self.assertIn("-H 1024", printed)

    def test_it_should_refuse_width_without_height(self) -> None:
        stderr = io.StringIO()
        with mock.patch.object(sys, "stderr", stderr):
            with self.assertRaises(SystemExit):
                MOD.main(["a cat", "--width", "1024", "--dry-run"])
        self.assertIn("together", stderr.getvalue())


class TestEditThroughMain(unittest.TestCase):
    """WHEN -i selects the edit path."""

    def test_it_should_pass_each_image_as_a_reference(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = MOD.parse_manifest(io.StringIO(SAMPLE_MANIFEST))
            (root / "models.txt").write_text(SAMPLE_MANIFEST, encoding="utf-8")
            _touch_roles(root, entries, LOCAL_ROLES)
            png = root / "in.png"
            png.write_bytes(_fake_png(960, 1280))
            png2 = root / "style.png"
            png2.write_bytes(_fake_png(64, 64))
            stdout = io.StringIO()
            with (
                mock.patch.dict(os.environ, _env(root, offload=True), clear=True),
                mock.patch.object(sys, "stdout", stdout),
            ):
                code = MOD.main(["-i", str(png), "-i", str(png2), "-p", "wear shorts", "--steps", "20", "--dry-run"])
            self.assertEqual(code, 0)
            printed = stdout.getvalue()
            self.assertIn(f"-r {png.resolve()} -r {png2.resolve()}", printed)
            self.assertIn("--steps 20", printed)
            self.assertNotIn(" -W ", f" {printed} ")

    def test_it_should_refuse_width_height_on_edit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = MOD.parse_manifest(io.StringIO(SAMPLE_MANIFEST))
            (root / "models.txt").write_text(SAMPLE_MANIFEST, encoding="utf-8")
            _touch_roles(root, entries, LOCAL_ROLES)
            png = root / "in.png"
            png.write_bytes(_fake_png(960, 1280))
            stderr = io.StringIO()
            with (
                mock.patch.dict(os.environ, _env(root, offload=True), clear=True),
                mock.patch.object(sys, "stderr", stderr),
            ):
                with self.assertRaises(SystemExit):
                    MOD.main(["-i", str(png), "-p", "wear shorts", "--width", "512", "--height", "512", "--dry-run"])
            self.assertIn("input image", stderr.getvalue())


class TestQwenTurboSchedule(unittest.TestCase):
    """WHEN ,image-qwen builds the Turbo LoRA sigma schedule."""

    def test_it_should_match_chatrlabs_1024_shift_and_tile_only_large_outputs(self) -> None:
        # FlowMatch time-shift sigmas at mu=0.6935483870967742, the max_shift in chatrlabs' 1024x1024 8-step workflow.
        expected = [1.0, 0.933358, 0.857192, 0.769302, 0.666756, 0.545554, 0.400096, 0.222292, 0.0]
        args = MOD.qwen_turbo_args(8, 1024, 1024)
        sigmas = [float(value) for value in args[args.index("--sigmas") + 1].split(",")]
        self.assertEqual(sigmas, expected)
        self.assertIn("--vae-tiling", args)
        self.assertNotIn("--vae-tiling", MOD.qwen_turbo_args(8, 512, 512))


class TestAddComfyQuant(unittest.TestCase):
    """WHEN a downloaded safetensors keeps its int8 layer configs only in __metadata__."""

    def test_it_should_add_comfy_quant_tensors_and_keep_tensor_bytes(self) -> None:
        import json
        import struct

        config = {"format": "int8_tensorwise", "convrot": True, "convrot_groupsize": 256}
        header = {
            "__metadata__": {
                "_quantization_metadata": json.dumps({"format": "int8_convrot", "layers": {"m.a": config}})
            },
            "m.a.weight": {"dtype": "I8", "shape": [2, 2], "data_offsets": [0, 4]},
            "m.a.weight_scale": {"dtype": "F32", "shape": [2, 1], "data_offsets": [4, 12]},
        }
        data = bytes(range(12))
        raw = json.dumps(header).encode()
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp) / "in.safetensors", Path(tmp) / "out.safetensors"
            src.write_bytes(struct.pack("<Q", len(raw)) + raw + data)
            self.assertTrue(MOD.add_comfy_quant(src, dst))
            blob = dst.read_bytes()
        size = struct.unpack("<Q", blob[:8])[0]
        out = json.loads(blob[8 : 8 + size])
        body = blob[8 + size :]
        self.assertEqual(size % 8, 0)
        for name in ("m.a.weight", "m.a.weight_scale"):
            begin, end = out[name]["data_offsets"]
            self.assertEqual(body[begin:end], data[slice(*header[name]["data_offsets"])])
        begin, end = out["m.a.comfy_quant"]["data_offsets"]
        self.assertEqual(out["m.a.comfy_quant"]["dtype"], "U8")
        self.assertEqual(json.loads(body[begin:end]), config)
        self.assertEqual(len(body), end)


class TestRunSdCli(unittest.TestCase):
    """WHEN sd-cli runs against an output path that already holds a file."""

    def test_it_should_keep_the_old_file_and_fail_when_sd_cli_writes_nothing(self) -> None:
        for cli in ("/usr/bin/true", "/usr/bin/false"):
            with self.subTest(cli=cli), tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / "keep.png"
                output.write_bytes(b"old")
                with mock.patch.object(sys, "stdout", io.StringIO()):
                    rc = MOD.run_sd_cli([cli], output, dry_run=False)
                self.assertNotEqual(rc, 0)
                self.assertEqual(output.read_bytes(), b"old")


class TestDefaultOutputCollision(unittest.TestCase):
    """WHEN a derived default output name already exists."""

    def test_it_should_pick_a_new_name_instead_of_overwriting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old = os.getcwd()
            os.chdir(tmp)
            try:
                Path("red-fox.png").write_bytes(b"earlier")
                Path("red-fox-1.png").write_bytes(b"earlier")
                self.assertEqual(MOD.default_gen_output("red fox").name, "red-fox-2.png")
            finally:
                os.chdir(old)


if __name__ == "__main__":
    unittest.main()
