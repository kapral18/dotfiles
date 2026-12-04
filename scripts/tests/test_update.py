"""Tests for ``home/exact_lib/exact_,update/main.sh`` output relay.

``_relay_output`` replaces the former ``sed`` prefix pipe. It must show a partial
line (an interactive prompt without a trailing newline) before the child finishes,
keep the per-line prefix, forward the child's exit status through ``PIPESTATUS``,
and end on a fresh line when the child stops mid-line.
"""

from __future__ import annotations

import json
import os
import pty
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAIN_SH = REPO / "home/exact_lib/exact_,update/main.sh"


def _relay_source() -> str:
    text = MAIN_SH.read_text(encoding="utf-8")
    match = re.search(r"^RELAY_POLL_SECONDS=.*?\n_relay_output\(\) \{\n.*?^\}\n", text, re.S | re.M)
    assert match, "_relay_output not found in main.sh"
    return match.group(0)


def _run_on_pty(script: str, timeout: float = 5.0) -> tuple[list[tuple[float, bytes]], int]:
    """Run ``script`` under bash with stdout on a pty; return timestamped chunks and exit status."""
    master, slave = pty.openpty()
    proc = subprocess.Popen(
        ["bash", "-c", _relay_source() + "\nC_DIM='' C_R=''\n" + script],
        stdin=subprocess.DEVNULL,
        stdout=slave,
        stderr=slave,
        close_fds=True,
    )
    os.close(slave)
    chunks: list[tuple[float, bytes]] = []
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        ready, _, _ = select.select([master], [], [], 0.05)
        if ready:
            try:
                data = os.read(master, 4096)
            except OSError:
                break
            if not data:
                break
            chunks.append((time.monotonic() - start, data))
        elif proc.poll() is not None:
            # drain anything left after exit
            ready, _, _ = select.select([master], [], [], 0.2)
            if ready:
                try:
                    data = os.read(master, 4096)
                    if data:
                        chunks.append((time.monotonic() - start, data))
                except OSError:
                    pass
            break
    os.close(master)
    return chunks, proc.wait(timeout=timeout)


class RelayOutputTests(unittest.TestCase):
    def test_partial_prompt_is_visible_before_child_finishes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            main = root / "main.sh"
            shutil.copyfile(MAIN_SH, main)
            bindir = root / "bin"
            bindir.mkdir()
            gh = bindir / "gh"
            gh.write_text(
                "#!/bin/sh\nprintf 'Continue? '\n"
                'IFS= read -r answer || exit 9\n[ "$answer" = yes ] || exit 10\n'
                "printf 'done\\n'\n"
            )
            gh.chmod(0o755)
            master, slave = pty.openpty()
            with subprocess.Popen(
                [shutil.which("bash") or "/bin/bash", str(main), "--only", "gh"],
                env={"HOME": str(root), "PATH": f"{bindir}:{os.defpath}"},
                cwd=root,
                stdin=subprocess.PIPE,
                stdout=slave,
                stderr=slave,
                start_new_session=True,
            ) as proc:
                os.close(slave)
                output = bytearray()
                try:
                    deadline = time.monotonic() + 5
                    while b"Continue? " not in output and time.monotonic() < deadline:
                        ready, _, _ = select.select([master], [], [], 0.1)
                        if ready:
                            output.extend(os.read(master, 4096))
                    self.assertIn(b"Continue? ", output, "prompt must appear before the child gets its answer")
                    self.assertIsNone(proc.poll(), "child must still be waiting for its answer")
                    assert proc.stdin is not None
                    proc.stdin.write(b"yes\n")
                    proc.stdin.flush()
                    while time.monotonic() < deadline:
                        ready, _, _ = select.select([master], [], [], 0.1)
                        if ready:
                            try:
                                chunk = os.read(master, 4096)
                            except OSError:
                                break
                            if not chunk:
                                break
                            output.extend(chunk)
                    self.assertEqual(proc.wait(timeout=2), 0)
                    self.assertIn(b"Continue? done", output)
                finally:
                    if proc.poll() is None:
                        os.killpg(proc.pid, signal.SIGKILL)
                    os.close(master)

    def test_prefix_on_every_line_and_child_status_forwarded(self) -> None:
        script = (
            "( printf 'one\\ntwo\\n'; exit 7 ) | _relay_output; rc=${PIPESTATUS[0]}; "
            'printf \'rc=%s\\n\' "$rc"; exit "$rc"'
        )
        chunks, rc = _run_on_pty(script)
        output = b"".join(data for _, data in chunks)
        self.assertEqual(rc, 7)
        self.assertIn("    │ one\r\n    │ two\r\nrc=7\r\n".encode(), output)

    def test_child_ending_mid_line_gets_newline(self) -> None:
        script = "printf 'no newline' | _relay_output; printf 'NEXT\\n'"
        chunks, rc = _run_on_pty(script)
        output = b"".join(data for _, data in chunks)
        self.assertEqual(rc, 0)
        self.assertIn("    │ no newline\r\nNEXT\r\n".encode(), output)


NATIVE_RUNNER = MAIN_SH.with_name("readonly_native_runner.py")

FAKE_DEKIT = r"""import json
import os
from pathlib import Path
import signal
import subprocess
import sys

root = Path(sys.argv[2])
command = sys.argv[3:]
config = json.loads((root / "dekit.yaml").read_text())
entry = {
    "command": command,
    "root": str(root),
    "config": config,
    "env": {key: os.environ.get(key) for key in ("HOME", "XDG_RUNTIME_DIR", "XDG_STATE_HOME")},
}
mode = os.environ.get("UPDATE_TEST_MODE", "complete")
try:
    if command == ["up"]:
        if mode == "remove_original":
            Path(os.environ["UPDATE_TEST_ORIGINAL_DEKIT"]).unlink()
        if mode == "up_failure":
            sys.exit(19)
        if mode not in ("early_q", "early_Q", "hold"):
            wrapper_rcs = {}
            for name, task in config["tasks"].items():
                if any(wrapper_rcs.get(dep) != 0 for dep in task.get("deps", ())):
                    continue
                env = dict(os.environ)
                for key, value in task["env"].items():
                    if value is None:
                        env.pop(key, None)
                    else:
                        env[key] = value
                wrapper_rcs[name] = subprocess.run(
                    task["cmd"], env=env, cwd=task["cwd"], start_new_session=True
                ).returncode
            entry["wrapper_rcs"] = wrapper_rcs
        if mode.startswith("token:"):
            (root / "uv.rc").write_text(mode[len("token:"):])
        if mode == "missing":
            (root / "uv.rc").unlink()
    elif command == ["attach", "--no-start"]:
        if mode == "attach_failure":
            sys.exit(23)
        if mode == "hold":
            Path(os.environ["UPDATE_TEST_READY"]).touch()
            while True:
                signal.pause()
    elif command == ["runner", "stop"]:
        if mode == "stop_failure":
            print("Error: Runner is not running.", file=sys.stderr)
            sys.exit(1)
    elif command == ["runner", "status", "--json"]:
        status = os.environ.get("UPDATE_TEST_RUNNER_STATUS", "running")
        if status == "query_failure":
            print('{"status":"absent"}')
            sys.exit(31)
        if status == "malformed":
            print("{")
        elif status == "wrong_shape":
            print("[]")
        else:
            print(json.dumps({"status": status}))
    else:
        sys.exit(42)
finally:
    with open(os.environ["UPDATE_TEST_CALLS"], "a") as log:
        log.write(json.dumps(entry) + "\n")
"""


class ParallelRunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="update-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.calls = self.root / "calls"
        self.steps = self.root / "steps"
        self.cwd = self.root / "cwd with 'quotes'"
        self.cwd.mkdir()
        self.main = self.cwd / "main.sh"
        self.main.write_text(MAIN_SH.read_text())
        (self.cwd / "native_runner.py").write_text(NATIVE_RUNNER.read_text())
        self.env = {
            **os.environ,
            "HOME": str(self.root),
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "UPDATE_TEST_CALLS": str(self.calls),
            "UPDATE_TEST_STEPS": str(self.steps),
            "UPDATE_TEST_READY": str(self.root / "ready"),
        }
        for key in ("XDG_RUNTIME_DIR", "XDG_STATE_HOME"):
            self.env.pop(key, None)
        for category in ("gh", "uv"):
            self.write_command(
                category,
                f"""#!/bin/bash
printf '{category}\\n' >> "$UPDATE_TEST_STEPS"
exit "${{UPDATE_TEST_{category.upper()}_RC:-0}}"
""",
            )
        self.write_command("dekit", f"#!{sys.executable}\n" + FAKE_DEKIT)

    def write_command(self, name: str, body: str) -> None:
        path = self.bin / name
        path.write_text(body)
        path.chmod(0o755)

    def run_update(self, args: list[str] | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["/bin/bash", str(self.main), *(args or ["--only", "gh,uv"])],
            env=self.env,
            cwd=self.cwd,
            capture_output=True,
            text=True,
            timeout=15,
        )

    def invocations(self) -> list[dict]:
        return [json.loads(line) for line in self.calls.read_text().splitlines()] if self.calls.exists() else []

    def test_when_native_jobs_complete_should_report_actual_category_results(self) -> None:
        self.env["UPDATE_TEST_UV_RC"] = "7"
        result = self.run_update(["--only", "gh,uv", "--verbose"])
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("1 updated", result.stdout)
        self.assertIn("1 failed", result.stdout)
        calls = self.invocations()
        self.assertEqual([call["command"] for call in calls], [["up"], ["attach", "--no-start"], ["runner", "stop"]])
        self.assertEqual(set(calls[0]["config"]["tasks"]), {"gh", "uv"})
        self.assertFalse(Path(calls[0]["root"]).exists())
        self.assertEqual(set(self.steps.read_text().splitlines()), {"gh", "uv"})

    def test_when_brew_or_mise_has_dependents_should_order_deps_and_unblock_on_failure(self) -> None:
        self.write_command(
            "brew",
            "#!/bin/bash\n"
            'if [ "$1" = upgrade ] && [ "$2" = --formula ]; then\n'
            '  if [ "${UPDATE_TEST_BREW_INT:-0}" = 1 ]; then kill -INT 0; fi\n'
            '  exit "${UPDATE_TEST_BREW_RC:-0}"\n'
            "fi\n"
            "exit 0\n",
        )
        self.write_command(
            "mise",
            '#!/bin/bash\nif [ "$1" = install ]; then exit "${UPDATE_TEST_MISE_RC:-0}"; fi\nexit 0\n',
        )
        self.write_command("gem", "#!/bin/bash\nexit 0\n")
        self.env["UPDATE_TEST_BREW_RC"] = "5"
        self.env["UPDATE_TEST_MISE_RC"] = "6"

        result = self.run_update(["--only", "brew,casks,gh,mise,uv,cargo,pnpm,gems,go"])

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("2 failed", result.stdout)
        launch = self.invocations()[0]
        actual_deps = {name: task.get("deps") for name, task in launch["config"]["tasks"].items()}
        expected_deps = {
            "brew": None,
            "casks": None,
            "gh": ["brew"],
            "mise": ["brew"],
            "uv": ["brew"],
            "cargo": ["mise"],
            "pnpm": ["mise"],
            "gems": ["mise"],
            "go": ["mise"],
        }
        self.assertEqual(actual_deps, expected_deps)
        self.assertEqual(launch["wrapper_rcs"]["brew"], 0)
        self.assertEqual(launch["wrapper_rcs"]["mise"], 0)
        self.assertEqual(set(launch["wrapper_rcs"]), set(expected_deps))

        self.calls.unlink()
        solo = self.run_update(["--only", "brew,casks"])

        self.assertEqual(solo.returncode, 1, solo.stdout + solo.stderr)
        solo_launch = self.invocations()[0]
        self.assertNotIn("deps", solo_launch["config"]["tasks"]["brew"])
        self.assertNotIn("deps", solo_launch["config"]["tasks"]["casks"])
        self.assertEqual(solo_launch["wrapper_rcs"]["brew"], 1)

        self.calls.unlink()
        self.env["UPDATE_TEST_BREW_INT"] = "1"
        interrupted = self.run_update(["--only", "brew,uv"])
        self.assertEqual(interrupted.returncode, 1, interrupted.stdout + interrupted.stderr)
        self.assertIn("uv starts after brew", interrupted.stdout)
        self.assertNotIn("gh, mise and uv", interrupted.stdout)
        int_launch = self.invocations()[0]
        self.assertEqual(int_launch["wrapper_rcs"], {"brew": 0, "uv": 0})
        self.assertIn("3 updated", interrupted.stdout)
        self.assertIn("1 failed", interrupted.stdout)

        self.calls.unlink()
        self.env.pop("UPDATE_TEST_BREW_INT", None)
        partial_mise = self.run_update(["--only", "brew,mise"])
        self.assertEqual(partial_mise.returncode, 1, partial_mise.stdout + partial_mise.stderr)
        self.assertIn("mise starts after brew", partial_mise.stdout)
        self.assertIn("the mise pane waits for its ,mise-bump menu", partial_mise.stdout)
        self.assertNotIn("cargo", partial_mise.stdout)
        self.assertEqual(self.invocations()[0]["wrapper_rcs"], {"brew": 0, "mise": 1})

    def test_when_a_parallel_lane_skips_should_count_it_as_skipped(self) -> None:
        (self.bin / "uv").unlink()
        result = self.run_update()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("1 updated", result.stdout)
        self.assertIn("1 skipped", result.stdout)

    def test_when_bypassed_should_run_only_selected_sequential_categories(self) -> None:
        cases = (
            (["--only", "gh"], {"gh"}),
            (["--only", "unknown"], set()),
            (["--skip", "dotfiles,brew,casks,mise,uv,cargo,pnpm,gems,go,manual"], {"gh"}),
            (["--only", "gh,uv", "--dry-run"], set()),
        )
        for args, expected in cases:
            with self.subTest(args=args):
                self.steps.unlink(missing_ok=True)
                result = self.run_update(args)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertFalse(self.calls.exists())
                actual = set(self.steps.read_text().splitlines()) if self.steps.exists() else set()
                self.assertEqual(actual, expected)
        (self.bin / "dekit").unlink()
        result = self.run_update()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(self.calls.exists())
        self.assertEqual(set(self.steps.read_text().splitlines()), {"gh", "uv"})

    def test_when_job_environment_is_restored_should_preserve_cwd_home_and_xdg(self) -> None:
        self.env["XDG_STATE_HOME"] = str(self.root / "original state")
        self.write_command(
            "gh",
            f"#!{sys.executable}\n"
            + "import json,os\nfrom pathlib import Path\n"
            + "Path(os.environ['UPDATE_TEST_STEPS']).write_text(json.dumps({"
            + "'cwd': os.getcwd(), 'home': os.environ['HOME'], "
            + "'runtime': os.environ.get('XDG_RUNTIME_DIR'), "
            + "'state': os.environ.get('XDG_STATE_HOME')}))\n",
        )
        self.write_command("uv", "#!/bin/bash\nexit 0\n")
        result = self.run_update()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            json.loads(self.steps.read_text()),
            {
                "cwd": str(self.cwd.resolve()),
                "home": str(self.root),
                "runtime": None,
                "state": str(self.root / "original state"),
            },
        )
        launch = self.invocations()[0]
        self.assertEqual(launch["config"]["kernel"]["path"], str(Path(launch["root"]) / "dekit"))
        self.assertNotEqual(launch["env"]["XDG_STATE_HOME"], self.env["XDG_STATE_HOME"])

    def test_when_original_executable_is_removed_during_startup_should_attach_and_stop(self) -> None:
        original = self.root / "Cellar" / "dekit" / "bin" / "dekit"
        original.parent.mkdir(parents=True)
        (self.bin / "dekit").rename(original)
        (self.bin / "dekit").symlink_to(original)
        self.env["UPDATE_TEST_MODE"] = "remove_original"
        self.env["UPDATE_TEST_ORIGINAL_DEKIT"] = str(original)
        result = self.run_update()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(original.exists())
        self.assertIn("2 updated", result.stdout)
        calls = self.invocations()
        self.assertEqual([call["command"] for call in calls], [["up"], ["attach", "--no-start"], ["runner", "stop"]])
        root = Path(calls[0]["root"])
        self.assertTrue(all(call["config"]["kernel"]["path"] == str(root / "dekit") for call in calls))
        self.assertFalse(root.exists())

    def test_when_closed_early_should_fail_incomplete_jobs_and_stop_owned_runner(self) -> None:
        for mode in ("early_q", "early_Q"):
            with self.subTest(mode=mode):
                self.calls.unlink(missing_ok=True)
                self.env["UPDATE_TEST_MODE"] = mode
                result = self.run_update()
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("0 updated", result.stdout)
                self.assertIn("2 failed", result.stdout)
                calls = self.invocations()
                self.assertEqual(calls[-1]["command"], ["runner", "stop"])
                self.assertFalse(Path(calls[0]["root"]).exists())

    def test_when_status_is_missing_or_malformed_should_never_count_it_as_success(self) -> None:
        for mode in ("missing", "token:0junk", "token:0 1", "token:", "token:00", "token:0\nextra"):
            with self.subTest(mode=mode):
                self.env["UPDATE_TEST_MODE"] = mode
                result = self.run_update()
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("1 updated", result.stdout)
                self.assertIn("1 failed", result.stdout)

    def prepare_manual(self) -> Path:
        template = (
            self.root
            / ".local/share/chezmoi/home/.chezmoiscripts/run_onchange_after_05-install-custom-packages.sh.tmpl"
        )
        template.parent.mkdir(parents=True)
        marker = self.root / "manual-ran"
        template.write_text(f"touch '{marker}'\n")
        self.write_command("chezmoi", "#!/bin/bash\ncat\n")
        return marker

    def test_when_startup_or_attach_fails_should_stop_and_skip_manual(self) -> None:
        marker = self.prepare_manual()
        for mode in ("up_failure", "attach_failure"):
            with self.subTest(mode=mode):
                self.calls.unlink(missing_ok=True)
                self.env["UPDATE_TEST_MODE"] = mode
                result = self.run_update(["--only", "gh,uv,manual"])
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("native dekit lifecycle failed", result.stdout)
                self.assertFalse(marker.exists())
                calls = self.invocations()
                self.assertEqual(calls[-1]["command"], ["runner", "stop"])
                self.assertFalse(Path(calls[0]["root"]).exists())

    def test_when_runner_already_stopped_should_finish_cleanup_and_run_manual(self) -> None:
        marker = self.prepare_manual()
        self.env["UPDATE_TEST_MODE"] = "stop_failure"
        self.env["UPDATE_TEST_RUNNER_STATUS"] = "absent"

        result = self.run_update(["--only", "gh,uv,manual"])
        root = Path(self.invocations()[0]["root"])
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(marker.exists(), "verified shutdown must allow the manual phase")
        self.assertFalse(root.exists())
        self.assertNotIn("Runner is not running", result.stderr)
        self.assertNotIn("native dekit lifecycle failed", result.stdout)

    def test_when_runner_absence_is_unverified_should_retain_root_and_skip_manual(self) -> None:
        marker = self.prepare_manual()
        for status in ("running", "unknown", "query_failure", "malformed", "wrong_shape"):
            with self.subTest(status=status):
                self.calls.unlink(missing_ok=True)
                self.env["UPDATE_TEST_MODE"] = "stop_failure"
                self.env["UPDATE_TEST_RUNNER_STATUS"] = status

                result = self.run_update(["--only", "gh,uv,manual"])

                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertFalse(marker.exists())
                root = Path(self.invocations()[0]["root"])
                self.addCleanup(shutil.rmtree, root)
                self.assertTrue(root.exists())
                self.assertTrue(os.access(root / "dekit", os.X_OK))
                self.assertIn(str(root), result.stderr)
                self.assertIn("Recovery:", result.stderr)
                self.assertIn("runner stop", result.stderr)

    def test_when_parent_receives_signal_should_wait_for_cleanup_and_skip_manual(self) -> None:
        marker = self.prepare_manual()
        for signum in (signal.SIGINT, signal.SIGTERM):
            for process_group in (False, True):
                with self.subTest(signal=signum, process_group=process_group):
                    self.calls.unlink(missing_ok=True)
                    ready = Path(self.env["UPDATE_TEST_READY"])
                    ready.unlink(missing_ok=True)
                    self.env["UPDATE_TEST_MODE"] = "hold"
                    proc = subprocess.Popen(
                        ["/bin/bash", str(self.main), "--only", "gh,uv,manual"],
                        env=self.env,
                        cwd=self.cwd,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        start_new_session=True,
                    )
                    try:
                        deadline = time.monotonic() + 10
                        while not ready.exists() and proc.poll() is None and time.monotonic() < deadline:
                            time.sleep(0.02)
                        self.assertTrue(ready.exists(), "native attach did not become ready")
                        if process_group:
                            os.killpg(proc.pid, signum)
                        else:
                            proc.send_signal(signum)
                        stdout, stderr = proc.communicate(timeout=10)
                        self.assertEqual(proc.returncode, 128 + signum, stdout + stderr)
                        calls = self.invocations()
                        self.assertEqual(calls[-1]["command"], ["runner", "stop"])
                        self.assertFalse(Path(calls[0]["root"]).exists())
                        self.assertFalse(marker.exists())
                    finally:
                        if proc.poll() is None:
                            os.killpg(proc.pid, signal.SIGKILL)
                            proc.communicate()


if __name__ == "__main__":
    unittest.main()
