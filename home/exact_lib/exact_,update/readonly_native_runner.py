#!/usr/bin/env python3
"""Own the native dekit runner for ,update's selected package categories."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

CATEGORIES = {"brew", "casks", "brew_cleanup", "manual", "gh", "mise", "cargo", "pnpm", "gems", "go", "uv"}
XDG_KEYS = ("XDG_RUNTIME_DIR", "XDG_STATE_HOME")


class NativeRunner:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.root: Path | None = None
        self.env = dict(os.environ)
        self.child: subprocess.Popen | None = None
        self.interrupted = 0
        self.cleaning = False
        self.cleanup_needed = False

    def on_signal(self, signum: int, _frame: object) -> None:
        if not self.interrupted:
            self.interrupted = signum
        if not self.cleaning and self.child is not None:
            try:
                self.child.terminate()
            except ProcessLookupError:
                pass

    def command(self, *args: str, capture: bool = False) -> int:
        self.child = subprocess.Popen(
            [self.dekit, "-C", str(self.root), *args],
            env=self.env,
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.PIPE if capture else None,
        )
        if self.interrupted and not self.cleaning:
            self.child.terminate()
        try:
            stdout, stderr = self.child.communicate()
            if capture and self.child.returncode:
                for output in (stdout, stderr):
                    if output:
                        sys.stderr.buffer.write(output)
            return self.child.returncode
        finally:
            self.child = None

    def prepare(self) -> None:
        binary = shutil.which("dekit")
        if binary is None:
            raise RuntimeError("dekit is not installed")
        self.root = Path(tempfile.mkdtemp(prefix="du-", dir="/tmp")).resolve()
        self.dekit = str(self.root / "dekit")
        shutil.copy2(Path(binary).resolve(), self.dekit)
        for name, key in (("runtime", "XDG_RUNTIME_DIR"), ("state", "XDG_STATE_HOME")):
            directory = self.root / name
            directory.mkdir(mode=0o700)
            self.env[key] = str(directory)
        task_env = {
            **{key: os.environ.get(key) for key in XDG_KEYS},
            "HOMEBREW_NO_INSTALL_CLEANUP": "1",
        }
        # dekit jobs start with umask 027; files a lane writes must get the caller's modes, and
        # chezmoi otherwise reports deployed 0644 files as mode changes.
        mask = os.umask(0)
        os.umask(mask)
        selected = set(self.args.categories)
        dependents = {
            "brew": {"gh", "mise", "uv", "brew_cleanup"},
            "casks": {"brew_cleanup"},
            "brew_cleanup": {"manual"},
        }
        dependents.setdefault("mise" if "mise" in selected else "brew", set()).update({"cargo", "pnpm", "gems", "go"})
        depended_on = set()
        for parent, children in dependents.items():
            waiting = [name for name in self.args.categories if name in children]
            if parent in selected and waiting:
                depended_on.add(parent)
                print(f"  →  After {parent}: {', '.join(waiting)}", flush=True)
        if "mise" in selected:
            print("  →  The mise pane waits for the ,mise-bump menu", flush=True)
        tasks = {}
        for category in self.args.categories:
            wrapper = self.root / f"{category}.sh"
            command = ["bash", str(Path(self.args.script).resolve()), "--only", category]
            if self.args.verbose:
                command.append("--verbose")
            completion = shlex.quote(str(self.root / f"{category}.rc"))
            # dekit starts dependents only after exit 0; real status stays in .rc.
            # Trapping INT lets a depended-on wrapper record rc=130 and exit 0 on Ctrl-C in its pane.
            exit_code = "0" if category in depended_on else '"$rc"'
            wrapper.write_text(
                "#!/usr/bin/env bash\n"
                + f"umask {mask:04o}\n"
                + ("trap : INT\n" if category in depended_on else "")
                + shlex.join(command)
                + '\nrc=$?\nprintf "%s\\n" "$rc" > '
                + completion
                + f"\nexit {exit_code}\n",
                encoding="utf-8",
            )
            tasks[category] = {
                "type": "job",
                "autostart": True,
                "cmd": ["bash", str(wrapper)],
                "cwd": os.getcwd(),
                "env": {**task_env, "UPDATE_TALLY_FILE": str(self.root / f"{category}.tally")},
            }
            deps = [parent for parent, children in dependents.items() if parent in selected and category in children]
            if deps:
                tasks[category]["deps"] = deps
        (self.root / "dekit.yaml").write_text(
            json.dumps({"kernel": {"path": self.dekit}, "tasks": tasks}), encoding="utf-8"
        )

    def collect(self) -> None:
        """Sum each lane's step tally. A lane with an unreadable exit status, or a failing one without a failed
        step in its tally, counts as one failure."""
        updated = skipped = failed = 0
        for category in self.args.categories:
            try:
                token = (self.root / f"{category}.rc").read_text(encoding="utf-8") if self.root else ""
            except (OSError, UnicodeError):
                token = ""
            if not re.fullmatch(r"(0|[1-9][0-9]*)\n?", token):
                failed += 1
                continue
            try:
                tally = [int(n) for n in (self.root / f"{category}.tally").read_text(encoding="utf-8").split()]
            except (OSError, UnicodeError, ValueError):
                tally = []
            if len(tally) != 3 or min(tally) < 0:
                tally = [1, 0, 0] if int(token) == 0 else [0, 0, 1]
            elif int(token) != 0 and tally[2] == 0:
                tally[2] = 1
            updated, skipped, failed = updated + tally[0], skipped + tally[1], failed + tally[2]
        Path(self.args.results).write_text(f"{updated} {skipped} {failed}\n", encoding="utf-8")

    def stop(self) -> bool:
        command = [self.dekit, "-C", str(self.root), "runner"]
        result = subprocess.run([*command, "stop"], env=self.env, capture_output=True)
        if result.returncode == 0:
            return True
        status = subprocess.run([*command, "status", "--json"], env=self.env, capture_output=True)
        try:
            state = json.loads(status.stdout)
        except ValueError:
            state = None
        if status.returncode == 0 and isinstance(state, dict) and state.get("status") == "absent":
            return True
        for output in (result.stdout, result.stderr, status.stderr):
            if output:
                sys.stderr.buffer.write(output)
        return False

    def run(self) -> int:
        rc = 0
        stopped = False
        for signum in (signal.SIGINT, signal.SIGTERM):
            signal.signal(signum, self.on_signal)
        try:
            self.prepare()
            if not self.interrupted:
                self.cleanup_needed = True
                rc = self.command("up", capture=True)
                if rc == 0 and not self.interrupted:
                    rc = self.command("attach", "--no-start")
        except (OSError, RuntimeError) as error:
            print(f"native dekit: {error}", file=sys.stderr)
            rc = 1
        finally:
            self.cleaning = True
            if self.cleanup_needed:
                try:
                    stopped = self.stop()
                except OSError as error:
                    print(f"native dekit stop: {error}", file=sys.stderr)
                if not stopped:
                    print(
                        f"native dekit cleanup failed; retained runner root: {self.root}\n"
                        f"Recovery: XDG_RUNTIME_DIR={shlex.quote(str(self.root / 'runtime'))} "
                        f"XDG_STATE_HOME={shlex.quote(str(self.root / 'state'))} "
                        f"{shlex.quote(self.dekit)} -C {shlex.quote(str(self.root))} runner stop",
                        file=sys.stderr,
                    )
                    rc = 1
            try:
                self.collect()
            except OSError as error:
                print(f"native dekit results: {error}", file=sys.stderr)
                rc = 1
            if self.root and (stopped or not self.cleanup_needed):
                shutil.rmtree(self.root)
        return 128 + self.interrupted if self.interrupted else (1 if rc else 0)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", required=True)
    parser.add_argument("--results", required=True)
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("categories", nargs="+")
    args = parser.parse_args()
    if not set(args.categories) <= CATEGORIES or len(set(args.categories)) != len(args.categories):
        parser.error("categories must be unique package update categories")
    return NativeRunner(args).run()


if __name__ == "__main__":
    sys.exit(main())
