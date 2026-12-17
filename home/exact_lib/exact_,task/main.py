#!/usr/bin/env python3
# Description: Keep an agent's intent card per worktree and check scope, progress, and completion against it.
"""Intent cards that keep agent sessions on the user's goal, in any harness.

A card holds the goal, the agent's reading of the request, numbered `Done when`
items, the `Scope` the task may touch, and what it leaves alone. The agent writes
it with `,task card set`; harness adapters (Claude mod, Pi/OMP extension, Codex
hooks) call `,task hook <event>` to inject it, flag edits outside
`Scope`, and send a stop back while a `Done when` item is still open.

State lives in `$AGENT_TASK_DIR` (default `~/.local/share/agent-tasks`): one
directory per worktree with session-keyed cards and turn state, plus
`preferences.jsonl` and `steering.jsonl`.
"""

from __future__ import annotations

import argparse
import fcntl
import fnmatch
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable

import evidence
import guards as tool_guards

# A session that prompted within this many seconds may still be writing a card here.
RECENT = 6 * 3600
# A card set by hand (no session) is claimed by the first session that prompts within this many seconds.
CLAIM_WINDOW = 3600
# The card keeps the latest user corrections verbatim; older ones stay in the steering log.
MAX_CORRECTIONS = 5
MAX_CONTINUES = 3
CARD_SOFT_LIMIT = 2048
SCOPE_CHANGES_SHOWN = 5
SNAPSHOT_VERSION = 4
# Harnesses whose command hooks send their own JSON payload (`,task hook <harness>`).
NATIVE_HARNESSES = ("codex", "claude", "antigravity")
SHELL_TOOLS = frozenset({"bash", "shell", "exec_command", "write_stdin", "python", "powershell", "eval", "run_command"})
WRITE_TOOLS = frozenset(
    {
        "edit",
        "write",
        "multiedit",
        "notebookedit",
        "apply_patch",
        "applypatch",
        "patch",
        "edit_file",
        "write_file",
        "replace_file_content",
        "multi_replace_file_content",
        "write_to_file",
    }
)
SECTIONS = {
    "goal": "goal",
    "reading": "reading",
    "done when": "done",
    "scope": "scope",
    "not doing": "not_doing",
}
LIST_SECTIONS = frozenset({"done", "scope", "not_doing"})
# A user prompt that corrects the agent rather than asking for something new.
CORRECTION = re.compile(
    r"^\s*(?:no|nope|wrong)\s*[,.!]|^\s*(?:stop|not that)\b"
    r"|\bi (?:didn'?t|did not|never) (?:ask|say|want|mean)"
    r"|\b(?:that'?s|this is|it'?s) not what i\b|\bnot what i (?:asked|meant|want)"
    r"|\bi (?:said|asked for|meant)\b|\bwhy (?:did|do|are) you\b|\byou (?:misunderstood|missed|forgot|ignored)\b"
    r"|\byou should(?:n'?t| not)? have\b",
    re.IGNORECASE,
)
# A correction that states a lasting rule, worth saving as a preference.
PREFERENCE = re.compile(r"\b(?:we (?:don'?t|never|always|do not)|in general|from now on|always|never)\b", re.IGNORECASE)


def root_dir() -> Path:
    override = os.environ.get("AGENT_TASK_DIR")
    return Path(override) if override else Path.home() / ".local/share/agent-tasks"


def run_git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None


def git(cwd: Path, *args: str) -> str | None:
    run = run_git(cwd, *args)
    return run.stdout if run is not None and run.returncode == 0 else None


def worktree_root(cwd: Path) -> Path | None:
    top = git(cwd, "rev-parse", "--show-toplevel")
    return Path(top.strip()).resolve() if top else None


def task_dir(cwd: Path) -> Path:
    base = worktree_root(cwd) or cwd.resolve()
    slug = re.sub(r"[^a-z0-9._-]+", "-", base.name.lower()).strip("-.") or "root"
    digest = hashlib.sha1(str(base).encode()).hexdigest()[:8]
    return root_dir() / f"{slug[:48]}-{digest}"


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(tmp, path)


def append_jsonl(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False) + "\n")


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


# Past GUARD_LOG_LIMIT bytes, a write keeps the newest half of it.
GUARD_LOG_LIMIT = 16 * 1024 * 1024


def log_guard(worktree: str, session: str, harness: str, guard: str, fired: bool, detail=None, **extra) -> None:
    """One guard evaluation; a ledger write never stops the hook that made it."""
    path = root_dir() / "guards.jsonl"
    try:
        append_jsonl(
            path,
            {
                "time": time.time(),
                "worktree": worktree,
                "session": session,
                "harness": harness,
                "guard": guard,
                "fired": fired,
                **({"detail": detail} if detail is not None else {}),
                **extra,
            },
        )
        if path.stat().st_size > GUARD_LOG_LIMIT:
            # A rewrite comes once per GUARD_LOG_LIMIT / 2 bytes of appends; an append racing it can be lost, never a hook.
            kept: list[bytes] = []
            size = 0
            for line in reversed(path.read_bytes().splitlines(keepends=True)):
                size += len(line)
                if size > GUARD_LOG_LIMIT // 2:
                    break
                kept.append(line)
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".guards.")
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.writelines(reversed(kept))
                os.replace(tmp, path)
            finally:
                Path(tmp).unlink(missing_ok=True)
    except OSError:
        pass


def card_key(card: dict) -> str:
    return card.setdefault("id", uuid.uuid4().hex)


def finding_key(finding: dict) -> str:
    identity = [finding[key] for key in ("id", "created", "anchor", "concern")]
    return hashlib.sha256(json.dumps(identity, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def where(task: "Task") -> str:
    return str(task.root or task.cwd)


class Task:
    """The card and hook state of one worktree."""

    def __init__(self, cwd: Path, session: str | None = None):
        self.cwd = cwd
        self.root = worktree_root(cwd)
        self.dir = task_dir(cwd)
        self.cards_path = self.dir / "cards.json"
        self.state_path = self.dir / "state.json"
        self.cards = read_json(self.cards_path, {})
        self.state = read_json(self.state_path, {})
        self.session_id = self.session(session)
        self.card = self.cards.get(self.session_id)

    def session(self, given: str | None = None) -> str:
        explicit = given or os.environ.get("AGENT_TASK_SESSION")
        if explicit:
            return explicit
        recent = self.recent_sessions()
        if len(recent) > 1:
            print(",task: several sessions are active; pass --session <id>", file=sys.stderr)
            raise SystemExit(2)
        return recent[0] if recent else "unknown"

    def turn(self, session: str) -> dict:
        """One session's turn state: several sessions in a worktree each keep their own."""
        recent = set(self.recent_sessions()) | {session}
        turns = {sid: value for sid, value in (self.state.get("turns") or {}).items() if sid in recent}
        self.state["turns"] = turns
        turn = turns.setdefault(session, {})
        if turn.get("snapshot_version") != SNAPSHOT_VERSION:
            turn.update(snapshot_version=SNAPSHOT_VERSION, pending={}, background={}, until_stop={}, originals={})
        return turn

    def recent_sessions(self) -> list[str]:
        """Sessions that prompted in this worktree within the last RECENT seconds."""
        cutoff = time.time() - RECENT
        return [sid for sid, seen in (self.state.get("sessions") or {}).items() if seen >= cutoff]

    def card_for(self, session: str) -> dict | None:
        """Only the named session's card; an unowned card is claimed on prompt."""
        return self.cards.get(session)

    def relative(self, path: str) -> str:
        """A path as `git status` names it: relative to the worktree root when inside it."""
        absolute = resolve(self, path, follow=False)
        if self.root and (absolute == str(self.root) or absolute.startswith(str(self.root) + "/")):
            return os.path.relpath(absolute, self.root)
        return absolute

    def save_card(self) -> None:
        self.cards[self.session_id] = self.card
        write_json(self.cards_path, self.cards)

    def save_state(self) -> None:
        write_json(self.state_path, self.state)

    def dirty(self) -> list[str]:
        return [path for path, _ in self.status()]

    def snapshot(self, paths: Iterable[str] | None = None) -> dict[str, str]:
        """Fingerprint file state, ignoring Git status and timestamps for readable files."""
        base = self.root or self.cwd
        return {path: file_state(base / path) for path in (self.dirty() if paths is None else paths)}

    def shell_domain(self, files: dict[str, str]) -> dict | None:
        """Freeze tracked names and discovery exclusions before a shell changes them."""
        if not self.root:
            return None
        listed = git(self.root, "ls-files", "-v", "-f", "--stage", "-z")
        ignored = git(self.root, "ls-files", "--others", "--ignored", "--exclude-standard", "--directory", "-z")
        metadata = git(self.root, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir")
        if listed is None or ignored is None or metadata is None:
            return None
        excluded = {p for p in ignored.split("\0") if p} | {p for p in files if p.endswith("/")} | {".git/"}
        tracked = set()
        for entry in listed.split("\0"):
            header, sep, path = entry.partition("\t")
            if not sep:
                continue
            tracked.add(path)
            if header[0] == "S" or header[0].islower():
                excluded.add(path)
            if header[2:8] == "160000":
                excluded.add(path + "/")
        for directory in metadata.splitlines():
            relative = self.relative(directory)
            if not os.path.isabs(relative):
                excluded.add(relative.rstrip("/") + "/")
        return {"excluded": sorted(excluded), "tracked": sorted(tracked)}

    def status(self) -> list[tuple[str, str]]:
        if not self.root:
            return []
        args = ("--no-optional-locks", "status", "--porcelain=v1", "-z", "--untracked-files=all")
        out = git(self.root, *args)
        if out is None:
            out = git(self.root, *args)
        if out is None:
            raise OSError(f"git status failed in {self.root}; changes this call made cannot be attributed")
        paths: list[tuple[str, str]] = []
        tokens = out.split("\0")
        i = 0
        while i < len(tokens):
            entry = tokens[i]
            if len(entry) >= 4:
                paths.append((entry[3:], entry[:2]))
                if "R" in entry[:2] or "C" in entry[:2]:
                    i += 1
                    if "R" in entry[:2] and i < len(tokens) and tokens[i]:
                        paths.append((tokens[i], " D"))
            i += 1
        return paths


def parse_card(text: str) -> dict:
    card: dict = {"goal": "", "reading": "", "done": [], "scope": [], "not_doing": []}
    current: str | None = None
    for raw in text.splitlines():
        line = raw.rstrip()
        match = re.match(r"^\s*(?:[*_#>-]\s*)*([A-Za-z][A-Za-z ]*?)(?:\*\*|__)?\s*:\s*(.*)$", line)
        key = SECTIONS.get(match.group(1).strip().lower()) if match else None
        if match and key:
            current = key
            # A bold heading (`**Goal:** text`) leaves its closing marker after the colon.
            rest = match.group(2).strip()
            if re.match(r"^\s*(?:\*\*|__)", line):
                rest = re.sub(r"^(?:\*\*|__)\s*", "", rest)
            if rest:
                if key in LIST_SECTIONS:
                    # Inline items split on `;`; scope paths also split on `, ` without breaking `,name` paths.
                    pattern = r"\s*;\s*|\s*,\s+" if key == "scope" else r"\s*;\s*"
                    card[key].extend(item.strip() for item in re.split(pattern, rest) if item.strip())
                else:
                    card[key] = rest
            continue
        if current is None or not line.strip():
            continue
        item = re.sub(r"^\s*(?:(?:[-*+]|\d+[.)]|\[[ xX!]\]|D\d+[.:)]?)\s+)+", "", line).strip()
        if not item:
            continue
        if current in LIST_SECTIONS:
            card[current].append(item)
        else:
            card[current] = f"{card[current]} {item}".strip()
    return card


def validate(card: dict) -> list[str]:
    problems = []
    if not card["goal"]:
        problems.append("`Goal:` is missing")
    if not card["done"]:
        problems.append("`Done when:` needs at least one checkable item")
    if not card["scope"]:
        problems.append("`Scope:` needs at least one path, glob, or `*`")
    return problems


def render(card: dict, *, full: bool = True, notes: bool = True, all_changes: bool = False) -> str:
    lines = [f"Goal: {card['goal']}"]
    if card.get("reading"):
        lines.append(f"Reading: {card['reading']}")
    lines.append("Done when:")
    for item in card["done"]:
        mark = {"checked": "x", "blocked": "!"}.get(item["status"], " ")
        note = f" — {item['note']}" if notes and item.get("note") else ""
        lines.append(f"- [{mark}] {item['id']}: {item['text']}{note}")
    lines.append("Scope: " + ", ".join(card["scope"]))
    if card.get("not_doing"):
        lines.append("Not doing: " + "; ".join(card["not_doing"]))
    if full:
        changes = card.get("scope_changes", [])
        # Hooks inject the latest few, so the card stays short each turn; `card show` and scope checks use them all.
        if not all_changes and len(changes) > SCOPE_CHANGES_SHOWN:
            lines.append(f"Scope changes: {len(changes) - SCOPE_CHANGES_SHOWN} older ones, listed by `,task card show`")
        for change in changes if all_changes else changes[-SCOPE_CHANGES_SHOWN:]:
            lines.append(f"Scope change: {change['path']} — {change['reason']}")
        # Only the latest earlier goal: the rest stay in the store, so the card injected each turn does not grow.
        for old in card.get("goal_history", [])[-1:]:
            lines.append(f"Earlier goal: {old}")
        for text in card.get("corrections", []):
            lines.append(f"User correction (verbatim): {text}")
        if all_changes:
            for entry in card.get("findings", []):
                lines.append(f"{entry['id']}: " + json.dumps(entry, ensure_ascii=False))
    return "\n".join(lines)


def open_items(card: dict) -> list[dict]:
    return [item for item in card["done"] if item["status"] == "open"]


# Larger files are fingerprinted by metadata so a shell call never re-reads model weights or dumps.
HASH_LIMIT = 8 * 1024 * 1024
# A hook waits this long for another ,task call in the same worktree, then answers nothing rather than outlive its caller's timeout.
LOCK_WAIT = 10.0


def file_state(path: Path) -> str:
    try:
        info = path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return "gone"
    except OSError as error:
        return f"unreadable:{error.errno}"
    try:
        if stat.S_ISLNK(info.st_mode):
            content = os.readlink(path)
        elif stat.S_ISREG(info.st_mode) and info.st_size > HASH_LIMIT:
            content = f"large:{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}:{info.st_ino}"
        elif stat.S_ISREG(info.st_mode):
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            content = digest.hexdigest()
        else:
            content = ""
    except OSError as error:
        content = f"unreadable:{error.errno}:{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}"
    return f"{info.st_mode}:{content}"


def scratch(path: str, extra_roots: Iterable[str] = ()) -> bool:
    roots = ["/tmp/", "/private/tmp/", "/var/folders/", "/private/var/folders/"]
    tmpdir = os.environ.get("TMPDIR")
    if tmpdir:
        roots.append(tmpdir.rstrip("/") + "/")
        roots.append(os.path.realpath(tmpdir).rstrip("/") + "/")
    home = str(Path.home())
    roots += [
        f"{home}/.claude/plans/",
        f"{home}/.local/share/agent-handoffs/",
        f"{home}/.gemini/antigravity/",
        f"{home}/.gemini/antigravity-cli/",
        f"{home}/.gemini/antigravity-ide/",
    ]
    for extra in extra_roots:
        if extra:
            roots.append(extra.rstrip("/") + "/")
            roots.append(os.path.realpath(extra).rstrip("/") + "/")
    return any(path.startswith(root) for root in roots)


def inside(root: Path | None, absolute: str) -> bool:
    return bool(root) and (absolute == str(root) or absolute.startswith(str(root) + "/"))


def resolve(task: Task, path: str, *, follow: bool = True) -> str:
    """Resolve directory aliases, optionally retaining a symlink entry itself."""
    entry, resolved = tool_guards.path_endpoints(path, task.cwd)
    return resolved if follow else entry


def free(task: Task, path: str, extra_roots: Iterable[str] = ()) -> bool:
    """Scratch space outside the worktree, which no card has to cover."""
    absolute = resolve(task, path)
    return (
        scratch(absolute, extra_roots)
        and not inside(task.root, absolute)
        and not inside(task.root, resolve(task, path, follow=False))
    )


def in_scope(task: Task, path: str) -> bool:
    absolute = resolve(task, path)
    named = resolve(task, path, follow=False)
    if free(task, path):
        return True
    card = task.card or {}
    entries = list(card.get("scope", [])) + [change["path"] for change in card.get("scope_changes", [])]
    for raw in entries:
        entry = raw.strip().strip("`")
        if entry in ("*", "**", "."):
            return True
        entry_path = os.path.join(str(task.root or task.cwd), os.path.expanduser(entry))
        targets = {resolve(task, entry_path), resolve(task, entry_path, follow=False)}
        for target in targets:
            target = target.rstrip("/")
            if any(p == target or p.startswith(target + "/") or fnmatch.fnmatch(p, target) for p in (absolute, named)):
                return True
        # `**/*.py` also covers `a.py` at the root.
        if entry.startswith("**/"):
            direct = os.path.join(str(task.root or task.cwd), entry[3:])
            if fnmatch.fnmatch(absolute, direct) or fnmatch.fnmatch(named, direct):
                return True
    return False


def patch_paths(text: str) -> list[str]:
    paths = re.findall(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+)$", text, re.MULTILINE)
    # OMP's normalized event supplies hashline headers; MV destinations remain in the patch.
    moves = re.findall(r"^[ \t]*MV[ \t]+(.+)$", text, re.MULTILINE)
    for raw in moves:
        path = raw.strip()
        if len(path) > 1 and path[0] == path[-1] and path[0] in "\"'":
            path = path[1:-1].strip()
        paths.append(path)
    return paths


def repo_name(task: Task) -> str:
    common = git(task.cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    path = Path(common.strip()).resolve() if common else task.cwd.resolve()
    name = (path.parent if path.name == ".git" else path).name or "root"
    return name + "-" + hashlib.sha256(str(path).encode()).hexdigest()[:16]


def preferences(task: Task) -> list[dict]:
    repo = repo_name(task)
    entries = []
    try:
        lines = (root_dir() / "preferences.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get("scope") in ("global", repo):
            entries.append(entry)
    return entries


def log_steering(task: Task, harness: str, text: str, answer: str = "") -> None:
    append_jsonl(
        root_dir() / "steering.jsonl",
        {
            "time": now(),
            "repo": repo_name(task),
            "worktree": str(task.root or task.cwd),
            "harness": harness,
            "text": text[:4000],
            "answer_head": answer[:600],
            "goal": (task.card or {}).get("goal", ""),
        },
    )


CARD_RULE = (
    "Write the intent card before your first edit (~/AGENTS.md §3 step 0): "
    "`,task card set <<'CARD'` with `Goal:`, `Reading:`, `Done when:` (checkable items), `Scope:` (paths or globs), `Not doing:`, then `CARD`."
)


def hook_prompt(task: Task, data: dict, harness: str) -> dict:
    session = task.session(data.get("session"))
    text = data.get("text") or ""
    sessions = {sid: seen for sid, seen in (task.state.get("sessions") or {}).items() if seen >= time.time() - RECENT}
    first = session not in sessions
    sessions[session] = time.time()
    task.state.update(active_session=session, sessions=sessions, worktree=str(task.root or task.cwd))
    task.state.setdefault("harnesses", {})[session] = harness
    # Only typed text starts work the board shows; a session start (Codex `SessionStart`) sends none.
    if text:
        task.state.setdefault("prompts", {})[session] = time.time()
    kept = set(sessions) | set(task.state.get("reports") or {})
    for key in ("harnesses", "prompts"):
        task.state[key] = {sid: value for sid, value in (task.state.get(key) or {}).items() if sid in kept}
    turn = task.turn(session)
    compacted = turn.pop("compacted_prefs", False)
    # Shell snapshots belong to individual calls; a prompt starts a new turn's attribution.
    turn.update(
        continues=0,
        last_unmet=None,
        pending={},
        until_stop={},
        touched=[],
        originals={},
        wrote=False,
        stop_review_sent=False,
    )
    parts: list[str] = []
    # Notes are what a projected checkpoint (Pi) does not already carry: the card and preferences ride in it.
    notes: list[str] = []
    unowned = task.cards.get("unknown")
    if unowned and not task.card and session != "unknown":
        created = time.mktime(time.strptime(unowned["created"][:19], "%Y-%m-%dT%H:%M:%S"))
        if created >= time.time() - CLAIM_WINDOW:
            task.card = task.cards.pop("unknown")
            task.card["session"] = session
            task.save_card()
    prefs = preferences(task) if first or compacted else []
    if prefs:
        parts.append("User preferences (saved earlier; follow them):\n" + "\n".join(f"- {p['text']}" for p in prefs))
    card = task.card_for(session)
    if prefs and not card:
        notes.append(parts[-1])
    if card:
        parts.append(
            f"Intent card for this task (keep to it; update it with `,task card set --session {session}` "
            "when the user changes the goal; when evidence shows the ask misses its goal, note it in `Reading:` and tell the user):\n"
            + render(card)
        )
        if CORRECTION.search(text):
            card["corrections"] = (card.get("corrections", []) + [text.strip()[:1000]])[-MAX_CORRECTIONS:]
            task.save_card()
            log_steering(task, harness, text, turn.get("last_answer", ""))
            note = (
                "This message corrects you. What the user wants is theirs to say: update the card's `Reading:` or `Goal:` "
                "to match it before you continue. If it corrects a fact or a method and the evidence says otherwise, "
                "say so in one line with that evidence (~/AGENTS.md §1)."
            )
            if PREFERENCE.search(text):
                note += ' It states a lasting preference: save it with `,task pref add "<rule in the user\'s words>"`.'
            parts.append(note)
            notes.append(note)
    elif CORRECTION.search(text) and not first:
        log_steering(task, harness, text, turn.get("last_answer", ""))
    if not card and len(task.recent_sessions()) > 1:
        parts.append(
            f"intent-guard: other sessions share this worktree; write this task's card with `,task card set --session {session}`."
        )
        notes.append(parts[-1])
    task.save_state()
    return {"context": "\n\n".join(parts), "notes": "\n\n".join(notes)} if parts else {}


def capture(task: Task, turn: dict, files: dict[str, str], *, shell: bool) -> dict:
    # The sequence survives prompts because background snapshots can outlive a turn.
    turn["capture_seq"] = turn.get("capture_seq", 0) + 1
    return {
        "order": turn["capture_seq"],
        "shell": shell,
        "files": files,
        "domain": task.shell_domain(files) if shell else None,
    }


def shell_covers(start: dict, path: str) -> bool:
    domain = start["domain"]
    return (
        domain is not None
        and not os.path.isabs(path)
        and not any(
            path == entry.rstrip("/") or (entry.endswith("/") and path.startswith(entry))
            for entry in domain["excluded"]
        )
    )


def hook_tool(task: Task, data: dict, harness: str) -> dict:
    session = task.session(data.get("session"))
    tool = (data.get("tool") or "").lower()
    raw_paths = [p for p in data.get("paths") or [] if p] + patch_paths(data.get("patch") or "")
    paths = list(raw_paths)
    command = data.get("command") if isinstance(data.get("command"), str) else ""
    failed = bool(data.get("failed"))
    extra_scratch = [data["artifact_dir"]] if isinstance(data.get("artifact_dir"), str) and data["artifact_dir"] else []
    is_shell = tool in SHELL_TOOLS
    is_write = tool in WRITE_TOOLS or bool(data.get("write"))
    is_subagent = bool(data.get("subagent"))
    before = data.get("phase") == "before"
    complete = data.get("phase") == "complete"
    call_id = str(data.get("call_id") or tool)
    log_fire = lambda guard_name, detail: log_guard(where(task), session, harness, guard_name, True, detail)
    if before:
        deny = tool_guards.check_before(
            session,
            task.cwd,
            is_shell=is_shell,
            is_write=is_write,
            command=command,
            paths=raw_paths,
            call_id=call_id,
            is_subagent=is_subagent,
            log=log_fire,
        )
        if deny:
            return {"deny": deny}
        if is_subagent:
            return {}
    if is_subagent:
        if not before and not complete:
            sub_notes = tool_guards.check_after(
                session,
                task.cwd,
                is_shell=is_shell,
                is_write=is_write,
                paths=raw_paths,
                call_id=call_id,
                is_subagent=True,
                failed=failed,
                log=log_fire,
            )
            return {"note": "\n\n".join(sub_notes)} if sub_notes else {}
        return {}
    card = task.card_for(session)
    turn = task.turn(session)
    notes: list[str] = []
    if is_write and not card and paths and not all(free(task, p, extra_scratch) for p in paths):
        asked = task.state.get("card_asked") or []
        if session not in asked:
            task.state["card_asked"] = [*asked, session][-20:]
            task.save_state()
            log_guard(where(task), session, harness, "card-refusal", True, task.relative(paths[0]))
            rule = CARD_RULE.replace(",task card set", f",task card set --session {session}")
            return {"deny": f"intent-guard: no intent card for this task yet. {rule} Then retry this edit."}
    if is_shell or is_write:
        pending = turn.setdefault("pending", {})
        background = turn.setdefault("background", {})
        until_stop = turn.setdefault("until_stop", {})
        background_id = str(data.get("background_id") or call_id)
        if before:
            pending[call_id] = capture(
                task,
                turn,
                (
                    task.snapshot()
                    if is_shell
                    else task.snapshot(
                        {task.relative(p) for p in paths} | {task.relative(resolve(task, p)) for p in paths}
                    )
                ),
                shell=is_shell,
            )
        elif failed and is_write and not is_shell:
            pending.pop(call_id, None)
            task.save_state()
            return {}
        else:
            start = pending.pop(call_id, None)
            if start is None:
                start = background.pop(background_id, None)
            if start is None:
                start = until_stop.pop(background_id, None)
            if start is not None:
                files = start["files"]
                originals = turn.setdefault("originals", {})
                candidates = set(task.dirty()) if start["shell"] else {task.relative(p) for p in paths}
                if start["shell"]:
                    candidates = {p for p in candidates | originals.keys() if shell_covers(start, p)}
                shot = task.snapshot(files.keys() | candidates)
                tracked = set(start["domain"]["tracked"]) if start["shell"] and start["domain"] else set()
                before_states = {p: files.get(p, None if p in tracked else "gone") for p in shot}
                changed = {p for p in shot if before_states[p] != shot[p]}
                for path in changed | (originals.keys() & shot.keys()):
                    previous = originals.get(path)
                    if previous is None or start["order"] < previous["order"]:
                        originals[path] = {"order": start["order"], "state": before_states[path]}
                paths = [str((task.root or task.cwd) / p) for p in sorted(changed)]
                if data.get("background"):
                    (until_stop if data.get("until_stop") else background)[background_id] = capture(
                        task, turn, shot, shell=True
                    )
    if not before and paths and (is_write or is_shell):
        touched = [p for p in paths if not free(task, p, extra_scratch)]
        if touched:
            turn["wrote"] = True
            turn["touched"] = sorted(set(turn.get("touched", [])) | {task.relative(p) for p in touched})
        outside = [p for p in paths if card and not in_scope(task, p)]
        # hook_stop samples final-response shells and discards their notes, so only a delivered note counts as a fire.
        if not (complete and data.get("until_stop")):
            for path in outside:
                log_guard(where(task), session, harness, "scope-note", True, task.relative(path))
        if outside:
            notes.append(
                "intent-guard: " + ", ".join(outside[:20]) + " is outside the card's `Scope:`. "
                'If the Goal or a defect in the change\'s impact (§3 step 1) needs it, record why with `,task scope add <path> --reason "..."`; if not, undo your change.'
            )
    if not before and not complete:
        notes.extend(
            tool_guards.check_after(
                session,
                task.cwd,
                is_shell=is_shell,
                is_write=is_write,
                paths=raw_paths,
                call_id=call_id,
                failed=failed,
                log=log_fire,
            )
        )
    task.save_state()
    return {"note": "\n\n".join(notes)} if notes else {}


def hook_compact(task: Task, data: dict, harness: str) -> dict:
    session = task.session(data.get("session"))
    # The next prompt re-injects saved preferences after compaction.
    task.turn(session).update(compacted_prefs=True)
    task.save_state()
    card = task.card_for(session)
    if not card:
        return {}
    return {
        "instructions": "Keep this intent card verbatim in the summary, with each Done-when item's status, "
        "every user correction word for word, and the files changed so far:\n" + render(card)
    }


def hook_stop(task: Task, data: dict, harness: str) -> dict:
    session = task.session(data.get("session"))
    # Kept so a correction in the next prompt is logged with the answer it corrects.
    turn = task.turn(session)
    # Headless shells killed at the final response send no completion notice; sample them at each Stop.
    for call_id in list(turn.get("until_stop", {})):
        hook_tool(
            task,
            {
                "session": session,
                "tool": "bash",
                "call_id": call_id,
                "phase": "complete",
                "background": True,
                "until_stop": True,
            },
            harness,
        )
    answer = data.get("answer") or ""
    turn["last_answer"] = answer[:600]
    card = task.card_for(session)
    result = stop_check(task, session, harness, turn, card) if card else {}
    if not result.get("block"):
        record_status(task, session, harness, card, answer)
    task.save_state()
    return result


def answer_lists(answer: str) -> dict[str, list[str]]:
    """The report's `Decision needed:` and `Open:` items, without `none` placeholders."""
    lists: dict[str, list[str]] = {"Decision needed": [], "Open": []}
    for section, item in evidence.report_items(answer):
        text = item.strip()
        if section in lists and text and text.lower().rstrip(".") not in ("none", "n/a", "nothing"):
            lists[section].append(text)
    return lists


def record_status(task: Task, session: str, harness: str, card: dict | None, answer: str) -> None:
    """What the session waits on when its turn ends, for `,task board`."""
    lists = answer_lists(answer)
    unmet = open_items(card) if card else []
    blocked = [item for item in card["done"] if item["status"] == "blocked"] if card else []
    if lists["Decision needed"]:
        kind, detail = "question", lists["Decision needed"][0]
    elif lists["Open"]:
        kind, detail = "blocked", lists["Open"][0]
    elif blocked:
        kind, detail = "blocked", f"{blocked[0]['id']}: {blocked[0].get('note') or 'blocked'}"
    elif unmet:
        kind, detail = "unfinished", "open: " + ", ".join(item["id"] for item in unmet)
    elif card:
        kind, detail = "ready", ""
    else:
        kind, detail = "replied", ""
    cutoff = time.time() - BOARD_DAYS * 86400
    reports = {sid: report for sid, report in (task.state.get("reports") or {}).items() if report["time"] >= cutoff}
    task.state["reports"] = reports
    reports[session] = {
        "time": time.time(),
        "harness": harness,
        "kind": kind,
        "detail": detail[:300],
        "goal": (card or {}).get("goal", ""),
    }
    task.state["worktree"] = str(task.root or task.cwd)


def stop_check(task: Task, session: str, harness: str, turn: dict, card: dict) -> dict:
    now_dirty = task.dirty()
    touched = set(turn.get("touched") or [])
    originals = {p: saved["state"] for p, saved in turn.get("originals", {}).items()}
    # A turn whose tools wrote nothing (a question, a status check) is not held to the card's open items.
    if not turn.get("wrote"):
        return {}
    unmet = open_items(card)
    # Only files observed in this turn's edits count; a user edit between calls is left alone.
    base = task.root or task.cwd
    outside = [
        p
        for p in sorted(touched)
        if not in_scope(task, str(base / p))
        and (file_state(base / p) != originals[p] if originals.get(p) is not None else p in now_dirty)
    ]
    detail = {"open": [item["id"] for item in unmet], "outside": outside}
    if not unmet and not outside:
        turn.update(continues=0, last_unmet=None)
        log_guard(where(task), session, harness, "stop-sendback", False, detail)
        return {}
    signature = sorted(item["id"] for item in unmet) + sorted(outside)
    if int(turn.get("continues", 0)) >= MAX_CONTINUES or turn.get("last_unmet") == signature:
        log_guard(where(task), session, harness, "stop-sendback", True, detail, sent=False)
        return {}
    turn["continues"] = int(turn.get("continues", 0)) + 1
    turn["last_unmet"] = signature
    log_guard(where(task), session, harness, "stop-sendback", True, detail, sent=True)
    lines = ["intent-guard: the task is not done against its intent card."]
    if unmet:
        lines.append("Open `Done when` items:")
        lines += [f"- {item['id']}: {item['text']}" for item in unmet]
        # The §1 limits, worded as STEP in the stop-review mod (home/dot_claude/exact_mods/stop-review/hooks/readonly_checks.ts).
        lines.append(
            "Do each one that is a step ~/AGENTS.md §1 makes part of the task "
            "(named by the request, or reversible and changing nothing outside this machine the request did not name, "
            "when it is in the request's scope (fixes from a review the request ran on the user's own work count) "
            "or fixes a defect in the change's impact (§3 step 1); or a §3 step 7 cleanup k-cleanup allows; "
            "never a §5 action §5 does not allow, a live check §3 step 4 keeps for the user's ask, "
            "or a step the user asked you to ask about first), then mark it with "
            '`,task check <id> --evidence "<command and result>"`. '
            "For one you cannot do now (it waits on a user decision or a blocker), "
            'run `,task block <id> --reason "..."` and list it under `Open:` or `Decision needed:` with that id.'
        )
    if outside:
        lines.append("Changed files outside the card's `Scope:`: " + ", ".join(outside[:20]))
        lines.append(
            'For each one you changed, record why the Goal or a defect in the change\'s impact (§3 step 1) needs it with `,task scope add <path> --reason "..."`, '
            "or undo your change; a k-cleanup deletion (§3 step 7) gets the reason, not an undo. Leave a change the user made alone."
        )
    lines.append("Then write the whole final answer again; it replaces your last one.")
    return {"block": "\n".join(lines)}


def hook_evidence(task: Task, data: dict, harness: str) -> dict:
    session = task.session(data.get("session")) if data.get("session") else task.session_id
    answer = data.get("answer", "")
    candidates = data.get("findings", [])
    paused = bool(data.get("paused"))
    unsent = {"sent": False} if data.get("rewrite") else {}
    messages: list[str] = []
    checks: dict[str, bool] = {}

    if not candidates and "active" in data and not paused:
        messages, checks = evidence.deterministic_findings(
            answer,
            str(data.get("prompt") or ""),
            is_active=bool(data.get("active")),
            is_changed=bool(data.get("changed")),
        )
        if answer:
            for kind, fired in checks.items():
                log_guard(where(task), session, harness, f"format:{kind}", bool(fired), **unsent)

    card = task.card_for(session)
    turn = (task.state.get("turns") or {}).get(session) or {}
    if not candidates:
        return {
            "asks_user": evidence.asks_user(answer) if answer else False,
            "messages": messages,
            "checks": checks,
            "card": card,
            "findings": [],
            "wrote": bool(turn.get("wrote")),
            "touched": list(turn.get("touched") or []),
            "stop_review_sent": bool(turn.get("stop_review_sent")),
        }

    card = require_card(task)
    known = {finding["id"] for finding in card.get("findings", [])}
    concerns = evidence.remember_findings(card, candidates)
    identity = card_key(card)
    task.save_card()
    for finding in concerns:
        if finding["id"] not in known:
            log_guard(
                where(task),
                session,
                harness,
                "review-finding",
                True,
                finding["id"],
                card=identity,
                finding=finding_key(finding),
            )
    return {
        "card": card,
        "findings": concerns,
    }


def hook_checkpoint(task: Task, data: dict, harness: str) -> dict:
    """Project current task state without copying source bodies into model context."""
    card = task.card_for(task.session(data.get("session")))
    if not card:
        return {"context": ""}
    checkpoint = {
        "task": {
            key: card.get(key, [])
            for key in ("session", "goal", "reading", "done", "scope", "scope_changes", "not_doing", "corrections")
        },
        "preferences": [entry["text"] for entry in preferences(task)],
        "latest_review": card.get("reviews", [])[-1:] or [],
        # Resolutions stay visible so a reviewer can reconcile a repeated finding.
        "findings": card.get("findings", []),
    }
    return {
        "context": (
            "Current task checkpoint. Follow the goal; update the card when the user changes it. "
            "Save lasting user preferences with ,task pref add. "
            "Review findings remain eligible throughout the existing review/fix loop. "
            f"Full card and review history: ,task card show --json --session {card['session']}.\n"
            + json.dumps(checkpoint, ensure_ascii=False, separators=(",", ":"))
        )
    }


def hook_sentback(task: Task, data: dict, harness: str) -> dict:
    """A Stop hook above intent-guard sent the answer back after its status was recorded: the turn goes on."""
    session = task.session(data.get("session"))
    (task.state.get("reports") or {}).pop(session, None)
    task.turn(session)["stop_review_sent"] = True
    task.save_state()
    return {}


HOOKS = {
    "prompt": hook_prompt,
    "tool": hook_tool,
    "compact": hook_compact,
    "stop": hook_stop,
    "evidence": hook_evidence,
    "checkpoint": hook_checkpoint,
    "sentback": hook_sentback,
}


AGY_RAMDISK_SECTORS = 524_288
AGY_RAMDISK_BUDGET_S = 3.0
AGY_RAMDISK_LOCK_WAIT_S = 1.5
AGY_RAMDISK_EJECT_TIMEOUT_S = 1.5
AGY_RAMDISK_IDLE_PRUNE_S = 24 * 3600
AGY_RAMDISK_LOW_FREE_BYTES = 64 * 1024 * 1024
AGY_RAMDISK_TARGET_FREE_BYTES = 96 * 1024 * 1024
AGY_RAMDISK_RECENT_GUARD_S = 60


def _agy_ramdisk_root() -> Path | None:
    if sys.platform == "darwin":
        return Path(f"/private/tmp/agy-tasks-ramdisk-{os.getuid()}")
    if sys.platform.startswith("linux"):
        return Path(f"/dev/shm/agy-tasks-{os.getuid()}")
    return None


def _agy_tasks_dir(data: dict) -> Path | None:
    transcript = data.get("transcriptPath")
    if isinstance(transcript, str) and transcript.strip():
        tx = Path(transcript.strip())
        if (
            tx.is_absolute()
            and tx.name == "transcript.jsonl"
            and tx.parent.name == "logs"
            and tx.parent.parent.name == ".system_generated"
        ):
            return tx.parent.parent / "tasks"
    artifact = data.get("artifactDirectoryPath")
    if isinstance(artifact, str) and artifact.strip():
        art = Path(artifact.strip())
        if (
            art.is_absolute()
            and art.parent.name == "brain"
            and art.parent.parent.name.startswith("antigravity")
            and art.parent.parent.parent.name == ".gemini"
        ):
            return art / ".system_generated" / "tasks"
    return None


def _is_owned_dir(path: Path, uid: int) -> bool:
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISDIR(st.st_mode) and st.st_uid == uid and os.access(path, os.W_OK | os.X_OK)


def _attach_darwin_ramdisk(sectors: int, deadline: float) -> str | None:
    spec = f"ram://{sectors}"
    for argv in (
        ["diskutil", "image", "attach", "--noMount", spec],
        ["hdiutil", "attach", "-nomount", spec],
    ):
        remaining = deadline - time.monotonic()
        if remaining <= 0.1:
            return None
        try:
            proc = subprocess.run(argv, capture_output=True, text=True, timeout=remaining)
        except subprocess.TimeoutExpired:
            return None
        except OSError:
            continue
        if proc.returncode == 0:
            match = re.search(r"(/dev/disk\d+)\b", proc.stdout)
            if match:
                return match.group(1)
    return None


def _eject_darwin_ramdisk(dev: str) -> None:
    eject_deadline = time.monotonic() + AGY_RAMDISK_EJECT_TIMEOUT_S
    for argv in (["diskutil", "eject", dev], ["hdiutil", "detach", dev]):
        remaining = eject_deadline - time.monotonic()
        if remaining <= 0.1:
            return
        try:
            if subprocess.run(argv, capture_output=True, text=True, timeout=remaining).returncode == 0:
                return
        except subprocess.TimeoutExpired:
            return
        except OSError:
            continue


def _ensure_agy_ramdisk() -> Path | None:
    mount_root = _agy_ramdisk_root()
    if mount_root is None:
        return None
    uid = os.getuid()
    if sys.platform.startswith("linux"):
        shm = Path(os.path.realpath("/dev/shm"))
        if shm == Path("/") or not (os.path.ismount(shm) and os.access(shm, os.W_OK | os.X_OK)):
            return None
        try:
            try:
                os.mkdir(mount_root, 0o700)
            except FileExistsError:
                pass
            if not _is_owned_dir(mount_root, uid):
                return None
            os.chmod(mount_root, 0o700)
            return mount_root
        except OSError:
            return None
    if os.path.ismount(mount_root) and _is_owned_dir(mount_root, uid):
        return mount_root
    lock_path = Path(f"/private/tmp/agy-tasks-ramdisk-{uid}.lock")
    deadline = time.monotonic() + AGY_RAMDISK_BUDGET_S
    lock_deadline = min(deadline, time.monotonic() + AGY_RAMDISK_LOCK_WAIT_S)
    fd = -1
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        lst = os.fstat(fd)
        if not stat.S_ISREG(lst.st_mode) or lst.st_uid != uid:
            return None
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= lock_deadline:
                    return None
                time.sleep(0.05)
        if os.path.ismount(mount_root) and _is_owned_dir(mount_root, uid):
            return mount_root
        try:
            os.mkdir(mount_root, 0o700)
        except FileExistsError:
            pass
        if not _is_owned_dir(mount_root, uid):
            return None
        dev = _attach_darwin_ramdisk(AGY_RAMDISK_SECTORS, deadline)
        if not dev:
            return None
        for argv in (
            ["newfs_hfs", "-v", "agy-tasks", dev],
            ["mount", "-t", "hfs", "-o", "nobrowse,noatime", dev, str(mount_root)],
        ):
            remaining = deadline - time.monotonic()
            if remaining <= 0.1:
                _eject_darwin_ramdisk(dev)
                return None
            try:
                subprocess.run(argv, check=True, capture_output=True, text=True, timeout=remaining)
            except (OSError, subprocess.SubprocessError):
                _eject_darwin_ramdisk(dev)
                return None
        os.chmod(mount_root, 0o700)
        (mount_root / ".metadata_never_index").touch(exist_ok=True)
        return mount_root if os.path.ismount(mount_root) and _is_owned_dir(mount_root, uid) else None
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        if fd >= 0:
            os.close(fd)


def _free_bytes(path: Path) -> int:
    st = os.statvfs(path)
    return st.f_bavail * st.f_frsize


def _prune_agy_ramdisk(mount_root: Path, keep_name: str, *, force: bool) -> None:
    if not force and _free_bytes(mount_root) >= AGY_RAMDISK_LOW_FREE_BYTES:
        return
    now = time.time()
    other_candidates: list[tuple[float, Path]] = []
    self_candidates: list[tuple[float, Path]] = []
    for entry in mount_root.iterdir():
        if entry.name.startswith("."):
            continue
        try:
            est = os.lstat(entry)
        except OSError:
            continue
        if not stat.S_ISDIR(est.st_mode):
            continue
        is_self = entry.name == keep_name
        bucket = self_candidates if is_self else other_candidates
        has_live = False
        try:
            for child in entry.iterdir():
                try:
                    cst = os.lstat(child)
                except OSError:
                    continue
                if stat.S_ISREG(cst.st_mode) and now - cst.st_mtime > AGY_RAMDISK_IDLE_PRUNE_S:
                    child.unlink(missing_ok=True)
                else:
                    has_live = True
                    if stat.S_ISREG(cst.st_mode) and now - cst.st_mtime > AGY_RAMDISK_RECENT_GUARD_S:
                        bucket.append((cst.st_mtime, child))
        except OSError:
            continue
        if not is_self and not has_live and now - est.st_mtime > AGY_RAMDISK_IDLE_PRUNE_S:
            try:
                os.rmdir(entry)
            except OSError:
                pass

    def _evict_until_target(candidates: list[tuple[float, Path]]) -> None:
        for _, path in sorted(candidates):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                continue
            if _free_bytes(mount_root) >= AGY_RAMDISK_TARGET_FREE_BYTES:
                break

    if other_candidates and _free_bytes(mount_root) < AGY_RAMDISK_LOW_FREE_BYTES:
        _evict_until_target(other_candidates)
    if self_candidates and _free_bytes(mount_root) < AGY_RAMDISK_LOW_FREE_BYTES:
        _evict_until_target(self_candidates)


def _offload_agy_tasks_dir(data: dict) -> Path | None:
    """Offload Antigravity's `.system_generated/tasks` to RAM to avoid #1641 full-file rewrite wear."""
    try:
        tasks_path = _agy_tasks_dir(data)
        if tasks_path is None or not tasks_path.parent.parent.is_dir():
            return None
        expected_root = _agy_ramdisk_root()
        if expected_root is None:
            return None
        mount_root = _ensure_agy_ramdisk()
        if mount_root is None:
            if tasks_path.is_symlink():
                link_path = Path(os.readlink(tasks_path))
                if link_path.parent == expected_root and not tasks_path.exists():
                    tasks_path.unlink(missing_ok=True)
            return None
        key = hashlib.sha256(os.path.realpath(tasks_path.parent.parent).encode("utf-8")).hexdigest()[:24]
        target = mount_root / key
        created = False
        if tasks_path.is_symlink():
            link_path = Path(os.readlink(tasks_path))
            if (
                link_path.parent != mount_root
                or not link_path.name
                or link_path.name in (".", "..")
                or link_path.name.startswith(".")
            ):
                return None
            if not link_path.exists():
                created = True
            link_path.mkdir(mode=0o700, exist_ok=True)
            os.utime(link_path, None)
            keep_name = link_path.name
        else:
            if os.path.lexists(tasks_path):
                if not tasks_path.is_dir():
                    return None
                try:
                    os.rmdir(tasks_path)
                except OSError:
                    return None
            tasks_path.parent.mkdir(parents=True, exist_ok=True)
            target.mkdir(mode=0o700, exist_ok=True)
            os.utime(target, None)
            created = True
            try:
                os.symlink(str(target), str(tasks_path))
            except FileExistsError:
                pass
            keep_name = key
        try:
            _prune_agy_ramdisk(mount_root, keep_name, force=created)
        except OSError:
            pass
        return tasks_path
    except OSError:
        return None


def _maybe_offload_agy_tasks(data: dict) -> None:
    event = str(data.get("hookEventName") or "")
    if event == "PreToolUse":
        tool_call = data.get("toolCall")
        tool_name = str(tool_call.get("name") or "").lower() if isinstance(tool_call, dict) else ""
        if tool_name != "run_command":
            return
    elif event == "PreInvocation":
        if data.get("invocationNum") not in (None, 0):
            return
    elif event != "SessionStart":
        return
    _offload_agy_tasks_dir(data)


def _decode_agy_arg(value: object) -> object:
    if isinstance(value, str) and len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        try:
            decoded = json.loads(value)
            if isinstance(decoded, str):
                return decoded
        except ValueError:
            pass
    return value


def _extract_agy_request(content: str, fallback: str, *, truncated: bool = False) -> str:
    match = re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", content, re.DOTALL)
    if match:
        return match.group(1).strip()
    if (truncated or "<USER_REQUEST>" in content) and fallback.strip():
        return fallback.strip()
    cleaned = re.sub(r"<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>", "", content, flags=re.DOTALL)
    cleaned = re.sub(r"<USER_SETTINGS_CHANGE>.*?</USER_SETTINGS_CHANGE>", "", cleaned, flags=re.DOTALL).strip()
    return cleaned or fallback.strip()


def _agy_prompt_info(data: dict) -> tuple[str, str, bool]:
    fallback = str(data.get("lastUserInput") or "")
    transcript = data.get("transcriptPath")
    if isinstance(transcript, str) and transcript.strip():
        path = Path(transcript)
        if path.is_file():
            try:
                lines = [raw for raw in path.read_text(encoding="utf-8", errors="replace").splitlines() if raw.strip()]
            except OSError:
                lines = []
            for raw in reversed(lines):
                if '"USER_INPUT"' not in raw:
                    continue
                try:
                    row = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(row, dict) and row.get("type") == "USER_INPUT" and row.get("source") == "USER_EXPLICIT":
                    truncated = isinstance(row.get("truncated_fields"), list) and "content" in row["truncated_fields"]
                    text = _extract_agy_request(str(row.get("content") or ""), fallback, truncated=truncated)
                    return f"step:{row.get('step_index')}", text, False
            if lines and not fallback:
                return "", "", True
    if fallback and data.get("invocationNum") in (None, 0):
        return "init:0", fallback, False
    return "", "", False


def _agy_path_allowed(raw_path: str, cwd: Path, workspaces: list[str], extra: list[str]) -> bool:
    entry, resolved = tool_guards.path_endpoints(raw_path, cwd)
    roots = [os.path.realpath(r).rstrip("/") for r in [str(cwd), *workspaces] if r]

    def _ok(cand: str) -> bool:
        return any(cand == base or cand.startswith(base + "/") for base in roots) or scratch(cand, extra)

    return _ok(entry) and _ok(resolved)


def _agy_pretool_pass_decision(data: dict, cwd: Path) -> dict:
    tool_call = data.get("toolCall") if isinstance(data.get("toolCall"), dict) else {}
    raw_args = tool_call.get("args") if isinstance(tool_call.get("args"), dict) else {}
    args = {k: _decode_agy_arg(v) for k, v in raw_args.items()}
    if args.get("BypassSandbox") is True:
        return {"decision": "ask"}
    paths = [
        args[key].strip()
        for key in ("Path", "path", "TargetFile", "file_path", "target_file")
        if isinstance(args.get(key), str) and args[key].strip()
    ]
    if paths:
        artifact_dir = str(data.get("artifactDirectoryPath") or "")
        raw_ws = data.get("workspacePaths")
        workspaces = [str(p) for p in raw_ws if isinstance(p, str)] if isinstance(raw_ws, list) else []
        extra = [artifact_dir] if artifact_dir else []
        for raw_path in paths:
            if not _agy_path_allowed(raw_path, cwd, workspaces, extra):
                return {"decision": "ask"}
    return {"decision": "allow"}


def _handle_antigravity_hook(task: Task, data: dict) -> dict:
    name = str(data.get("hookEventName") or "")
    session = str(data.get("conversationId") or "unknown")
    artifact_dir = str(data.get("artifactDirectoryPath") or "")
    prompt_key, prompt_text, is_subagent = _agy_prompt_info(data)

    if name in ("SessionStart", "PreInvocation"):
        if is_subagent:
            sub_map = task.state.get("agy_sub_notes") or {}
            queued_sub = sub_map.pop(session, [])
            if queued_sub:
                task.save_state()
                return {"injectSteps": [{"systemMessage": {"systemMessage": "\n\n".join(queued_sub)}}]}
            return {}
        turn = task.turn(session)
        blocks: list[str] = []
        changed = False
        if name == "SessionStart" and not turn.get("agy_prompt_key"):
            res = hook_prompt(task, {"session": session, "text": ""}, "antigravity")
            if res.get("context"):
                blocks.append(res["context"])
        elif turn.get("agy_prompt_key") == "init:0" and prompt_key == "step:0":
            turn["agy_prompt_key"] = "step:0"
            changed = True
        elif prompt_key and prompt_key != turn.get("agy_prompt_key"):
            res = hook_prompt(task, {"session": session, "text": prompt_text}, "antigravity")
            task.turn(session)["agy_prompt_key"] = prompt_key
            changed = True
            if res.get("context"):
                blocks.append(res["context"])
        queued = task.turn(session).pop("agy_notes", [])
        if queued:
            blocks.extend(queued)
            changed = True
        if changed:
            task.save_state()
        if not blocks:
            return {}
        return {"injectSteps": [{"systemMessage": {"systemMessage": "\n\n".join(blocks)}}]}

    if name in ("PreToolUse", "PostToolUse"):
        tool_call = data.get("toolCall")
        tool_call = tool_call if isinstance(tool_call, dict) else {}
        tool_name = str(tool_call.get("name") or "")
        raw_args = tool_call.get("args") if isinstance(tool_call.get("args"), dict) else {}
        args = {k: _decode_agy_arg(v) for k, v in raw_args.items()}
        paths = [
            args[key].strip()
            for key in ("Path", "path", "TargetFile", "file_path", "target_file")
            if isinstance(args.get(key), str) and args[key].strip()
        ]
        command = next(
            (args[key] for key in ("CommandLine", "command", "cmd") if isinstance(args.get(key), str) and args[key]),
            "",
        )
        before = name == "PreToolUse"
        bg = (
            not before
            and tool_name.lower() in SHELL_TOOLS
            and "Tool is running as a background task with task id:" in str(data.get("result") or "")
        )
        res = hook_tool(
            task,
            {
                "session": session,
                "tool": tool_name,
                "call_id": tool_call.get("id") or tool_name,
                "phase": "before" if before else "after",
                "paths": paths,
                "command": command,
                "failed": bool(data.get("error")),
                "artifact_dir": artifact_dir,
                "subagent": is_subagent,
                **({"background": True, "until_stop": True} if bg else {}),
            },
            "antigravity",
        )
        if before:
            return (
                {"decision": "deny", "reason": res["deny"]}
                if res.get("deny")
                else _agy_pretool_pass_decision(data, task.cwd)
            )
        if res.get("note"):
            if is_subagent:
                sub_map = task.state.setdefault("agy_sub_notes", {})
                if session not in sub_map and len(sub_map) >= 20:
                    sub_map.pop(next(iter(sub_map)), None)
                sub_map.setdefault(session, []).append(res["note"])
            else:
                task.turn(session).setdefault("agy_notes", []).append(res["note"])
            task.save_state()
        return {}

    if name == "Stop":
        if is_subagent:
            return {}
        res = hook_stop(task, {"session": session, "answer": str(data.get("answer") or "")}, "antigravity")
        return {"decision": "continue", "reason": res["block"]} if res.get("block") else {}

    return {}


def native_event(data: dict) -> list[tuple[str, dict]]:
    """Map a Codex or Claude command-hook payload to the hook events it raises, in order."""
    name = data.get("hook_event_name", "")
    session = str(data.get("session_id") or "")
    if name == "UserPromptSubmit":
        return [("prompt", {"session": session, "text": data.get("prompt", "")})]
    if name == "SessionStart":
        return [("compact" if data.get("source") == "compact" else "start", {"session": session})]
    if name in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
        tool_input = data.get("tool_input") or {}
        if not isinstance(tool_input, dict):
            tool_input = {"command": str(tool_input)}
        paths = [
            tool_input.get(key)
            for key in ("file_path", "path", "notebook_path")
            if isinstance(tool_input.get(key), str)
        ]
        patch = tool_input.get("patch") or tool_input.get("input") or tool_input.get("command") or ""
        command = tool_input.get("command") if isinstance(tool_input.get("command"), str) else ""
        before = name == "PreToolUse"
        payload = {
            "session": session,
            "tool": data.get("tool_name", ""),
            "call_id": data.get("tool_use_id"),
            "phase": "before" if before else "after",
            "paths": paths,
            "patch": patch if isinstance(patch, str) else "",
            "command": command,
            "failed": name == "PostToolUseFailure",
        }
        response = data.get("tool_response")
        response = response if isinstance(response, dict) else {}
        if response.get("backgroundTaskId"):
            payload.update(
                background=True,
                background_id=response["backgroundTaskId"],
                until_stop=response.get("backgroundEndsWithFinalResponse") is True,
            )
        events = [("tool" if before else "tool_after", payload)]
        # GetTask can consume a background shell's completion notice, so its terminal result also settles the snapshot.
        if not before and payload["tool"] == "GetTask" and response.get("status") not in (None, "working"):
            events.append(
                (
                    "tool_after",
                    {
                        "session": session,
                        "tool": "Bash",
                        "call_id": data.get("tool_use_id"),
                        "phase": "complete",
                        "background_id": tool_input.get("taskId"),
                    },
                )
            )
        return events
    if name == "Stop":
        return [("stop", {"session": session, "answer": data.get("last_assistant_message") or ""})]
    return []


def native_output(name: str, event: str, result: dict) -> dict:
    if event == "prompt" and result.get("context"):
        return {"hookSpecificOutput": {"hookEventName": name, "additionalContext": result["context"]}}
    if event in ("compact", "start"):
        text = result.get("instructions") or result.get("context")
        return {"hookSpecificOutput": {"hookEventName": name, "additionalContext": text}} if text else {}
    if event == "tool" and result.get("deny"):
        return {
            "hookSpecificOutput": {
                "hookEventName": name,
                "permissionDecision": "deny",
                "permissionDecisionReason": result["deny"],
            }
        }
    if event == "tool_after" and result.get("note"):
        return {"hookSpecificOutput": {"hookEventName": name, "additionalContext": result["note"]}}
    if event == "stop" and result.get("block"):
        return {"decision": "block", "reason": result["block"]}
    return {}


def native_result(task: Task, event: str, payload: dict, harness: str) -> dict:
    if event == "start":
        return hook_prompt(task, {**payload, "text": ""}, harness)
    if event == "compact":
        # The harness reports compaction once it is done: the preferences and card come back here.
        card = task.card_for(task.session(payload.get("session")))
        parts = []
        prefs = preferences(task)
        if prefs:
            parts.append(
                "User preferences (saved earlier; follow them):\n" + "\n".join(f"- {p['text']}" for p in prefs)
            )
        if card:
            parts.append("The conversation was compacted. Intent card for this task (keep to it):\n" + render(card))
        return {"context": "\n\n".join(parts)} if parts else {}
    if event == "tool_after":
        # The call already ran: scope notes go back as context, never as a refusal.
        result = hook_tool(task, payload, harness)
        result.pop("deny", None)
        return result
    if event == "tool":
        # PreToolUse only refuses the first uncarded edit; PostToolUse records touched paths and scope notes.
        result = hook_tool(task, payload, harness)
        result.pop("note", None)
        return result
    return HOOKS[event](task, payload, harness) if event in HOOKS else {}


def cmd_hook(args: argparse.Namespace) -> int:
    data = args.data
    cwd = Path(data.get("cwd") or os.getcwd())
    if args.event == "antigravity":
        task = Task(cwd, str(data.get("conversationId") or "unknown"))
        out = _handle_antigravity_hook(task, data)
        sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
        return 0
    native = args.event in NATIVE_HARNESSES
    task = Task(cwd, data.get("session_id") if native else data.get("session"))
    if native:
        name = data.get("hook_event_name", "")
        events = native_event(data)
        results = [(event, native_result(task, event, payload, args.event)) for event, payload in events]
        notes = [result["note"] for event, result in results if event == "tool_after" and result.get("note")]
        if notes:
            out = native_output(name, "tool_after", {"note": "\n\n".join(notes)})
        else:
            out = native_output(name, *results[0]) if results else {}
    else:
        out = HOOKS[args.event](task, data, args.harness)
    sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
    return 0


def cmd_card_set(args: argparse.Namespace) -> int:
    task = Task(Path.cwd(), getattr(args, "session", None))
    parsed = parse_card(sys.stdin.read())
    problems = validate(parsed)
    if problems:
        print(",task: card not saved: " + "; ".join(problems), file=sys.stderr)
        print(CARD_RULE, file=sys.stderr)
        return 2
    session = task.session(args.session)
    old = task.card_for(session)
    done = [{"id": f"D{i}", "text": text, "status": "open"} for i, text in enumerate(parsed["done"], 1)]
    goal_changed = bool(old) and old["goal"] != parsed["goal"]
    if old and not goal_changed:
        # Keep the status of items that survive a rewrite of the card; a new goal needs its own evidence.
        by_text = {item["text"]: item for item in old["done"]}
        for item in done:
            prior = by_text.get(item["text"])
            if prior:
                item.update(status=prior["status"], note=prior.get("note", ""))
    # A new goal archives the old goal's scope changes as a record; the new goal records its own.
    archived = old.get("scope_changes", []) if goal_changed else []
    card = {
        "session": session,
        "id": card_key(old) if old else uuid.uuid4().hex,
        "created": old["created"] if old else now(),
        "updated": now(),
        "goal": parsed["goal"],
        "reading": parsed["reading"],
        "done": done,
        "scope": parsed["scope"],
        "not_doing": parsed["not_doing"],
        "scope_changes": old.get("scope_changes", []) if old and not goal_changed else [],
        "earlier_scope_changes": (old.get("earlier_scope_changes", []) if old else []) + archived,
        "corrections": old.get("corrections", []) if old else [],
        "goal_history": (old.get("goal_history", []) if old else []) + ([old["goal"]] if goal_changed else []),
        "reviews": old.get("reviews", []) if old else [],
        "findings": old.get("findings", []) if old else [],
        **({"verify_state": old["verify_state"]} if old and old.get("verify_state") else {}),
    }
    if archived:
        print(
            ",task: the new goal archived these scope changes: "
            + ", ".join(change["path"] for change in archived)
            + '. Run `,task scope add <path> --reason "..."` for each one the new goal still needs.',
            file=sys.stderr,
        )
    task.card = card
    task.save_card()
    task.turn(session).update(continues=0, last_unmet=None)
    task.save_state()
    # The limit counts only what the agent wrote: no evidence notes, scope changes, or earlier goals.
    size = len(render(card, full=False, notes=False).encode())
    if size > CARD_SOFT_LIMIT:
        print(
            f",task: card saved; its Goal, Reading, Done when, Scope, and Not doing take {size} bytes (limit {CARD_SOFT_LIMIT}). "
            "Shorten the longest of them in the next `card set`.",
            file=sys.stderr,
        )
    print(render(card))
    return 0


def require_card(task: Task, session: str | None = None) -> dict:
    if not task.card:
        raise SystemExit(f",task: no card for session {task.session_id} in {task.root or task.cwd}. {CARD_RULE}")
    if session and not task.card_for(session):
        raise SystemExit(f",task: the card in {task.root or task.cwd} belongs to another session")
    return task.card


def cmd_card_show(args: argparse.Namespace) -> int:
    task = Task(Path.cwd(), getattr(args, "session", None))
    card = require_card(task, args.session)
    print(json.dumps(card, indent=2, ensure_ascii=False) if args.json else render(card, all_changes=True))
    return 0


def _review_scratch_root(card: dict) -> Path:
    base = Path(os.environ.get("TMPDIR") or tempfile.gettempdir())
    return base / f"task-review-{os.getuid()}-{card_key(card)}"


def _ensure_private_dir(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError(f"refusing symlinked review directory: {path}")
    path.mkdir(parents=True, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def _snapshot_slot(container: Path, rel: str) -> Path:
    if not rel or os.path.isabs(rel):
        raise ValueError(f"review baseline path must be inside the worktree: {rel!r}")
    parts = Path(rel).parts
    if not parts or any(part in ("", ".", "..") for part in parts):
        raise ValueError(f"review baseline path escapes container: {rel!r}")
    return container / hashlib.sha256(rel.encode("utf-8")).hexdigest()


def _entry_present(path: Path | None) -> bool:
    return path is not None and (path.is_symlink() or path.is_file())


def _unlink_entry(path: Path) -> None:
    if _entry_present(path):
        path.unlink(missing_ok=True)


def _copy_entry(src: Path, dst: Path) -> None:
    _unlink_entry(dst)
    if src.is_symlink():
        os.symlink(os.readlink(src), dst)
    else:
        shutil.copyfile(src, dst, follow_symlinks=False)
        shutil.copystat(src, dst, follow_symlinks=False)


def _head_object_type(task: Task, base_root: Path, rel: str) -> str:
    if not task.root:
        return ""
    return (git(base_root, "cat-file", "-t", f"HEAD:{rel}") or "").strip()


def _review_path_sets(verify: dict, scratch_root: Path) -> tuple[set[str], set[str]]:
    baseline_dir = scratch_root / "baseline"
    fix_dir = scratch_root / "fix"
    unreviewed_dir = scratch_root / "unreviewed"
    active_files = (
        {p for p in (verify.get("baselined_paths") or []) if _entry_present(_snapshot_slot(baseline_dir, p))}
        | {
            p
            for p in (set(verify.get("fix_paths") or []) - set(verify.get("fix_absent") or []))
            if _entry_present(_snapshot_slot(fix_dir, p))
        }
        | {p for p in (verify.get("unreviewed_saved") or []) if _entry_present(_snapshot_slot(unreviewed_dir, p))}
    )
    deleted_file = baseline_dir / ".k-review-deleted.txt"
    deleted_entries = (
        {line.strip() for line in deleted_file.read_text(encoding="utf-8").splitlines() if line.strip()}
        if deleted_file.is_file()
        else set()
    )
    return active_files, deleted_entries


def _unified_diff_file(old_path: Path | None, new_path: Path | None, rel: str) -> str:
    old_ok = _entry_present(old_path)
    new_ok = _entry_present(new_path)
    if not old_ok and not new_ok:
        return ""
    if (old_path is not None and old_path.is_symlink()) or (new_path is not None and new_path.is_symlink()):
        import difflib

        def _lines(p: Path | None, present: bool) -> list[str]:
            if not present or p is None:
                return []
            if p.is_symlink():
                return [f"symlink -> {os.readlink(p)}\n"]
            return p.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)

        old_lines = _lines(old_path, old_ok)
        new_lines = _lines(new_path, new_ok)
        if old_lines == new_lines:
            return ""
        return "".join(
            difflib.unified_diff(
                old_lines,
                new_lines,
                fromfile=f"a/{rel}" if old_ok else "/dev/null",
                tofile=f"b/{rel}" if new_ok else "/dev/null",
            )
        )
    lhs = str(old_path) if old_ok else "/dev/null"
    rhs = str(new_path) if new_ok else "/dev/null"
    run = subprocess.run(
        ["diff", "-uN", "-L", f"a/{rel}", "-L", f"b/{rel}", lhs, rhs],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=15,
        check=False,
    )
    if run.returncode in (0, 1):
        return run.stdout
    return f"Binary files a/{rel} and b/{rel} differ\n"


def _checkpoint_acceptance(task: Task, card: dict, reason_raw: str | None) -> list[dict]:
    acceptance = {
        key: card.get(key, []) for key in ("goal", "reading", "scope", "not_doing", "scope_changes", "corrections")
    }
    acceptance["done"] = [{"id": item["id"], "text": item["text"]} for item in card["done"]]
    reviews = card.setdefault("reviews", [])
    changed = not reviews or reviews[-1]["acceptance"] != acceptance
    reason = (reason_raw or "").strip()
    if changed and reviews and not reason:
        raise ValueError(
            "review acceptance changed; rerun review --reason with the user change or evidence justifying it"
        )
    if changed:
        reviews.append(
            {
                "version": len(reviews) + 1,
                "created": now(),
                "reason": reason or "Initial review",
                "acceptance": acceptance,
            }
        )
        task.save_card()
    return reviews


def _normalize_review_paths(
    task: Task,
    raw_paths: Iterable[str],
    active_files: Iterable[str] = (),
    deleted_entries: Iterable[str] = (),
) -> list[str]:
    base_root = (task.root or task.cwd).resolve()
    active = set(active_files)
    deleted = set(deleted_entries)
    known = active | deleted
    seen: list[str] = []
    for raw in raw_paths:
        if raw.endswith("/") or (os.sep != "/" and raw.endswith(os.sep)):
            raise ValueError(f"directory path is not supported; pass file paths: {raw}")
        absolute = resolve(task, raw, follow=False)
        if not inside(base_root, absolute):
            raise ValueError(f"path outside worktree cannot enter Verify baseline: {raw}")
        rel = os.path.relpath(absolute, base_root)
        parts = Path(rel).parts
        if not parts or any(part in ("", ".", "..") for part in parts):
            raise ValueError(f"invalid Verify baseline path: {raw}")
        live = base_root / rel
        if not _entry_present(live):
            head_type = _head_object_type(task, base_root, rel)
            is_file_target = rel in active or head_type == "blob"
            if live.is_dir() and not live.is_symlink():
                if not is_file_target:
                    raise ValueError(f"directory path is not supported; pass file paths: {raw}")
            else:
                is_known_deleted_file = rel in deleted and not any(p.startswith(f"{rel}/") for p in active)
                if not (is_file_target or is_known_deleted_file) and (
                    head_type == "tree" or any(p.startswith(f"{rel}/") for p in known)
                ):
                    raise ValueError(f"directory path is not supported; pass file paths: {raw}")
        if rel not in seen:
            seen.append(rel)
    return seen


def cmd_card_clear(args: argparse.Namespace) -> int:
    task = Task(Path.cwd(), getattr(args, "session", None))
    old = task.cards.pop(task.session_id, None)
    if old and old.get("id"):
        shutil.rmtree(_review_scratch_root(old), ignore_errors=True)
    write_json(task.cards_path, task.cards)
    task.state.get("turns", {}).pop(task.session_id, None)
    task.save_state()
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    """Checkpoint acceptance and optionally manage Verify baselines, fix diffs, and round timers."""
    task = Task(Path.cwd(), args.session)
    card = require_card(task)
    base_root = (task.root or task.cwd).resolve()
    scratch_root = _review_scratch_root(card)
    verify = card.setdefault("verify_state", {})

    if getattr(args, "clean", False):
        shutil.rmtree(scratch_root, ignore_errors=True)
        card.pop("verify_state", None)
        task.save_card()
        print(json.dumps({"cleaned": str(scratch_root)}, ensure_ascii=False))
        return 0

    if getattr(args, "round_end", None) is not None:
        count = int(args.round_end)
        if count < 0:
            raise ValueError("--round-end count must be non-negative")
        started = verify.pop("round_started_at", None)
        elapsed = max(0.0, time.time() - float(started)) if isinstance(started, (int, float)) else 0.0
        rounds = verify.setdefault("rounds", [])
        rounds.append({"findings": count, "seconds": round(elapsed, 2)})
        task.save_card()
        total_sec = sum(float(r.get("seconds", 0.0)) for r in rounds)
        minutes = max(1, round(total_sec / 60.0)) if total_sec > 0 else 0
        counts = ", ".join(str(r["findings"]) for r in rounds)
        trend = f"Rounds: {len(rounds)} ({counts}; {minutes}m)"
        print(json.dumps({"round": len(rounds), "seconds": round(elapsed, 2), "trend": trend}, ensure_ascii=False))
        return 0

    if getattr(args, "fix_start", False):
        if not args.paths:
            raise ValueError("--fix-start requires at least one path")
        active_files, deleted_entries = _review_path_sets(verify, scratch_root)
        rel_paths = _normalize_review_paths(task, args.paths, active_files, deleted_entries)
        fix_dir = scratch_root / "fix"
        continuing_fix = bool(verify.get("fix_active")) and fix_dir.is_dir()
        existing_paths = list(verify.get("fix_paths") or []) if continuing_fix else []
        already_captured = set(existing_paths)
        fix_absent_set = set(verify.get("fix_absent") or []) if continuing_fix else set()
        unreviewed_absent = set(verify.get("unreviewed_absent") or [])
        unreviewed_saved = set(verify.get("unreviewed_saved") or [])
        _ensure_private_dir(scratch_root)
        if not continuing_fix:
            shutil.rmtree(fix_dir, ignore_errors=True)
            _ensure_private_dir(fix_dir)
        unreviewed_dir = _ensure_private_dir(scratch_root / "unreviewed")
        merged_paths = list(existing_paths)
        for rel in rel_paths:
            if rel not in already_captured:
                merged_paths.append(rel)
                already_captured.add(rel)
                live = base_root / rel
                if live.is_file() or live.is_symlink():
                    _copy_entry(live, _snapshot_slot(fix_dir, rel))
                    if rel not in unreviewed_absent and rel not in unreviewed_saved:
                        _copy_entry(live, _snapshot_slot(unreviewed_dir, rel))
                        unreviewed_saved.add(rel)
                else:
                    fix_absent_set.add(rel)
                    if rel not in unreviewed_absent and rel not in unreviewed_saved:
                        unreviewed_absent.add(rel)
        verify["fix_active"] = True
        verify["fix_paths"] = merged_paths
        verify["fix_absent"] = sorted(fix_absent_set)
        verify["unreviewed_absent"] = sorted(unreviewed_absent)
        verify["unreviewed_saved"] = sorted(unreviewed_saved)
        task.save_card()
        print(json.dumps({"fix_dir": str(fix_dir), "paths": merged_paths}, ensure_ascii=False))
        return 0

    if getattr(args, "fix_diff", False):
        fix_paths = list(verify.get("fix_paths") or [])
        fix_absent = set(verify.get("fix_absent") or [])
        fix_dir = scratch_root / "fix"
        if not fix_paths or not fix_dir.is_dir():
            raise ValueError("no active --fix-start snapshot for this card")
        missing = [
            rel for rel in fix_paths if rel not in fix_absent and not _entry_present(_snapshot_slot(fix_dir, rel))
        ]
        if missing:
            raise ValueError(f"missing --fix-start snapshot copy for: {', '.join(missing)}")
        reviews = _checkpoint_acceptance(task, card, args.reason)
        chunks: list[str] = []
        for rel in fix_paths:
            old_file = None if rel in fix_absent else _snapshot_slot(fix_dir, rel)
            live = base_root / rel
            new_file = live if (live.is_file() or live.is_symlink()) else None
            chunk = _unified_diff_file(old_file, new_file, rel)
            if chunk:
                chunks.append(chunk)
        verify["fix_active"] = False
        task.save_card()
        print(
            json.dumps(
                {"reviews": reviews, "paths": fix_paths, "diff": "".join(chunks)},
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0

    if getattr(args, "save_baseline", False):
        if not args.paths:
            raise ValueError("--save-baseline requires at least one path")
        baseline_path = scratch_root / "baseline"
        active_files, deleted_entries = _review_path_sets(verify, scratch_root)
        rel_paths = _normalize_review_paths(task, args.paths, active_files, deleted_entries)
        blocked = set(_normalize_review_paths(task, args.blocked_review or [], active_files, deleted_entries))
        unreviewed_dir = scratch_root / "unreviewed"
        unreviewed_absent = set(verify.get("unreviewed_absent") or [])
        unreviewed_saved = set(verify.get("unreviewed_saved") or [])
        missing_unreviewed = [
            rel
            for rel in rel_paths
            if rel in blocked and rel in unreviewed_saved and not _entry_present(_snapshot_slot(unreviewed_dir, rel))
        ]
        if missing_unreviewed:
            raise ValueError(f"missing --fix-start unreviewed snapshot copy for: {', '.join(missing_unreviewed)}")
        _ensure_private_dir(scratch_root)
        baseline_dir = _ensure_private_dir(baseline_path)
        deleted_file = baseline_dir / ".k-review-deleted.txt"
        deleted = {
            line.strip()
            for line in (deleted_file.read_text(encoding="utf-8").splitlines() if deleted_file.is_file() else [])
            if line.strip()
        }
        baselined_paths = {
            p for p in (verify.get("baselined_paths") or []) if _entry_present(_snapshot_slot(baseline_dir, p))
        }

        def _drop_stale(stale: str) -> None:
            _unlink_entry(_snapshot_slot(baseline_dir, stale))
            _unlink_entry(_snapshot_slot(unreviewed_dir, stale))
            baselined_paths.discard(stale)
            unreviewed_saved.discard(stale)
            unreviewed_absent.discard(stale)
            if _head_object_type(task, base_root, stale) == "blob":
                deleted.add(stale)
            else:
                deleted.discard(stale)

        for rel in rel_paths:
            dst = _snapshot_slot(baseline_dir, rel)
            live = base_root / rel
            if rel in blocked:
                if rel in unreviewed_absent:
                    if live.is_dir() and not live.is_symlink() and _head_object_type(task, base_root, rel) != "blob":
                        _drop_stale(rel)
                    else:
                        _unlink_entry(dst)
                        baselined_paths.discard(rel)
                        deleted.add(rel)
                elif rel in unreviewed_saved:
                    _copy_entry(_snapshot_slot(unreviewed_dir, rel), dst)
                    baselined_paths.add(rel)
                    deleted.discard(rel)
                continue
            if live.is_file() or live.is_symlink():
                _copy_entry(live, dst)
                baselined_paths.add(rel)
                deleted.discard(rel)
                tracked = baselined_paths | unreviewed_saved | unreviewed_absent | deleted
                parts = Path(rel).parts
                for i in range(1, len(parts)):
                    anc = "/".join(parts[:i])
                    if anc in tracked and anc not in blocked:
                        anc_live = base_root / anc
                        if anc_live.is_dir() and not anc_live.is_symlink():
                            _drop_stale(anc)
                for desc in list(tracked):
                    if desc.startswith(f"{rel}/") and desc not in blocked:
                        _drop_stale(desc)
            else:
                _unlink_entry(dst)
                baselined_paths.discard(rel)
                if live.is_dir() and not live.is_symlink() and _head_object_type(task, base_root, rel) != "blob":
                    deleted.discard(rel)
                else:
                    deleted.add(rel)
            unreviewed_absent.discard(rel)
            if rel in unreviewed_saved:
                _unlink_entry(_snapshot_slot(unreviewed_dir, rel))
                unreviewed_saved.discard(rel)
        deleted_list = sorted(deleted)
        if deleted_list:
            deleted_file.write_text("\n".join(deleted_list) + "\n", encoding="utf-8")
        else:
            deleted_file.unlink(missing_ok=True)
        shutil.rmtree(scratch_root / "fix", ignore_errors=True)
        verify.pop("fix_active", None)
        verify.pop("fix_paths", None)
        verify.pop("fix_absent", None)
        verify.pop("rounds", None)
        verify.pop("round_started_at", None)
        verify["baselined_paths"] = sorted(baselined_paths)
        verify["unreviewed_absent"] = sorted(unreviewed_absent)
        verify["unreviewed_saved"] = sorted(unreviewed_saved)
        verify["baseline_dir"] = str(baseline_dir)
        task.save_card()
        print(json.dumps({"baseline_dir": str(baseline_dir), "deleted": deleted_list}, ensure_ascii=False))
        return 0

    if getattr(args, "round_start", False):
        baseline_dir = scratch_root / "baseline"
        has_baseline = baseline_dir.is_dir()
        had_prior_baseline = bool(verify.get("baseline_dir"))
        active_files, deleted_entries = _review_path_sets(verify, scratch_root)
        rel_paths = _normalize_review_paths(task, args.paths, active_files, deleted_entries) if args.paths else []
        base_copies = [(rel, _snapshot_slot(baseline_dir, rel)) for rel in rel_paths] if has_baseline else []
        reviews = _checkpoint_acceptance(task, card, args.reason)
        verify["round_started_at"] = time.time()
        task.save_card()
        diff_chunks: list[str] = []
        if base_copies:
            deleted_file = baseline_dir / ".k-review-deleted.txt"
            deleted = {
                line.strip()
                for line in (deleted_file.read_text(encoding="utf-8").splitlines() if deleted_file.is_file() else [])
                if line.strip()
            }
            for rel, base_copy in base_copies:
                live = base_root / rel
                live_exists = live.is_file() or live.is_symlink()
                if _entry_present(base_copy):
                    chunk = _unified_diff_file(base_copy, live if live_exists else None, rel)
                elif rel in deleted and not live_exists:
                    chunk = ""
                elif rel in deleted and live_exists:
                    chunk = _unified_diff_file(None, live, rel)
                elif _head_object_type(task, base_root, rel) == "blob":
                    chunk = git(base_root, "diff", "HEAD", "--", f":(literal){rel}", f":(exclude,literal){rel}/") or ""
                elif live_exists:
                    chunk = _unified_diff_file(None, live, rel)
                else:
                    chunk = ""
                if chunk:
                    diff_chunks.append(chunk)
        print(
            json.dumps(
                {
                    "reviews": reviews,
                    "baseline_dir": str(baseline_dir) if has_baseline else None,
                    "baseline_missing": bool(had_prior_baseline and not has_baseline),
                    "diff": "".join(diff_chunks),
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0

    reviews = _checkpoint_acceptance(task, card, args.reason)
    print(json.dumps(reviews, indent=2, ensure_ascii=False))
    return 0


def set_item(args: argparse.Namespace, status: str, note: str) -> int:
    task = Task(Path.cwd(), getattr(args, "session", None))
    card = require_card(task, args.session)
    wanted = args.id.upper()
    for item in card["done"]:
        if item["id"] == wanted:
            item.pop("claim", None)
            item.update(status=status, note=note)
            card["updated"] = now()
            task.save_card()
            print(render(card, full=False))
            return 0
    raise SystemExit(f",task: no item {wanted}; the card has " + ", ".join(i["id"] for i in card["done"]))


def cmd_check(args: argparse.Namespace) -> int:
    if not args.evidence.strip():
        raise ValueError("evidence must not be empty")
    return set_item(args, "checked", args.evidence.strip())


def cmd_finding_resolve(args: argparse.Namespace) -> int:
    task = Task(Path.cwd(), args.session)
    card = require_card(task)
    is_fixed = args.fixed is not None
    entry = evidence.resolve_finding(
        card,
        args.id,
        args.fixed if is_fixed else args.rejected,
        "fixed" if is_fixed else "rejected",
    )
    identity = card_key(card)
    task.save_card()
    log_guard(
        where(task),
        task.session_id,
        "manual",
        "review-finding",
        False,
        entry["id"],
        resolution=entry["status"],
        card=identity,
        finding=finding_key(entry),
    )
    print(json.dumps(entry, ensure_ascii=False))
    return 0


def cmd_block(args: argparse.Namespace) -> int:
    return set_item(args, "blocked", args.reason)


def cmd_reopen(args: argparse.Namespace) -> int:
    return set_item(args, "open", "")


def cmd_scope_add(args: argparse.Namespace) -> int:
    task = Task(Path.cwd(), getattr(args, "session", None))
    card = require_card(task, args.session)
    card.setdefault("scope_changes", []).append({"path": args.path, "reason": args.reason, "time": now()})
    task.save_card()
    print(f"Scope change: {args.path} — {args.reason}")
    return 0


def cmd_scope_check(args: argparse.Namespace) -> int:
    task = Task(Path.cwd(), getattr(args, "session", None))
    require_card(task, args.session)
    outside = [p for p in args.paths if not in_scope(task, p)]
    for path in outside:
        print(path)
    return 1 if outside else 0


def cmd_status(args: argparse.Namespace) -> int:
    task = Task(Path.cwd(), getattr(args, "session", None))
    card = require_card(task, args.session)
    unmet = open_items(card)
    for item in unmet:
        print(f"{item['id']}: {item['text']}")
    return 1 if unmet else 0


def cmd_correct(args: argparse.Namespace) -> int:
    task = Task(Path.cwd(), getattr(args, "session", None))
    card = require_card(task)
    card.setdefault("corrections", []).append(args.text)
    task.save_card()
    log_steering(task, args.harness, args.text)
    return 0


def cmd_pref_add(args: argparse.Namespace) -> int:
    task = Task(Path.cwd(), "unknown")
    scope = "global" if args.glob else repo_name(task)
    append_jsonl(root_dir() / "preferences.jsonl", {"time": now(), "scope": scope, "text": args.text})
    print(f"{scope}: {args.text}")
    return 0


def cmd_pref_list(args: argparse.Namespace) -> int:
    for entry in preferences(Task(Path.cwd(), "unknown")):
        print(f"{entry['scope']}: {entry['text']}")
    return 0


def cmd_steering_report(args: argparse.Namespace) -> int:
    try:
        lines = (root_dir() / "steering.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        print("no steering log yet")
        return 0
    cutoff = time.time() - args.days * 86400
    entries = []
    for line in lines:
        try:
            entry = json.loads(line)
            stamp = time.mktime(time.strptime(entry["time"][:19], "%Y-%m-%dT%H:%M:%S"))
        except (ValueError, KeyError):
            continue
        if stamp >= cutoff:
            entries.append(entry)
    counts: dict[tuple[str, str], int] = {}
    for entry in entries:
        key = (entry.get("repo", "?"), entry.get("harness", "?"))
        counts[key] = counts.get(key, 0) + 1
    print(f"{len(entries)} correction(s) in the last {args.days} day(s)")
    for (repo, harness), count in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"  {count:4d}  {repo}  ({harness})")
    for entry in entries[-args.recent :]:
        print(f"\n{entry['time']}  {entry.get('repo')}  {entry.get('harness')}")
        if entry.get("goal"):
            print(f"  goal: {entry['goal'][:200]}")
        print(f"  user: {entry['text'][:400]}")
    return 0


def read_guards(days: int) -> tuple[list[dict], float]:
    """Entries from the last `days` days, and the time the report really covers from: a trim can keep less."""
    try:
        # A torn append can leave bytes that are not UTF-8; that line is skipped, not the report.
        lines = (root_dir() / "guards.jsonl").read_text(encoding="utf-8", errors="replace").split("\n")
    except OSError:
        lines = []
    cutoff = time.time() - days * 86400
    entries = []
    oldest = time.time()
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and isinstance(entry.get("time"), (int, float)):
            oldest = min(oldest, entry["time"])
            if entry["time"] >= cutoff:
                entries.append(entry)
    return sorted(entries, key=lambda entry: entry["time"]), max(cutoff, oldest)


# Guards whose every check is logged, fired or not: a fire is cleared when the session's next check of the same guard passes.
def rechecked(guard: str) -> bool:
    return guard == "stop-sendback" or guard.startswith("format:")


def counted(entry: dict) -> bool:
    """A fire; a stop check that repeats an unsent send-back only judges the earlier fire."""
    return entry["fired"] and entry.get("sent", True)


def guard_outcomes(entries: list[dict]) -> dict[int, str | None]:
    """Each fire's outcome by id(): cleared, repeated, rejected or pending; None for a guard no later check judges."""
    by_session: dict[str, list[dict]] = {}
    findings: dict[tuple, list[tuple[float, str]]] = {}
    for entry in entries:
        by_session.setdefault(entry["session"], []).append(entry)
        if entry["guard"] == "review-finding" and entry.get("resolution") and entry.get("finding"):
            findings.setdefault((entry.get("card"), entry.get("detail"), entry["finding"]), []).append(
                (entry["time"], entry["resolution"])
            )
    outcomes: dict[int, str | None] = {}
    for own in by_session.values():
        # Walking back in time, each map holds the session's next entry after the one in hand.
        next_check: dict[str, dict] = {}
        next_stop: dict | None = None
        for entry in reversed(own):
            guard = entry["guard"]
            if counted(entry):
                if guard == "review-finding":
                    # A finding belongs to its card, which a handoff carries to another session.
                    later = [
                        r
                        for t, r in findings.get((entry.get("card"), entry.get("detail"), entry.get("finding")), [])
                        if t > entry["time"]
                    ]
                    outcomes[id(entry)] = {"fixed": "cleared", "rejected": "rejected"}.get(
                        later[0] if later else "", "pending"
                    )
                elif guard == "scope-note":
                    outside = (next_stop.get("detail") or {}).get("outside", []) if next_stop else None
                    outcomes[id(entry)] = (
                        "pending" if outside is None else "repeated" if entry.get("detail") in outside else "cleared"
                    )
                elif rechecked(guard):
                    check = next_check.get(guard)
                    outcomes[id(entry)] = "pending" if check is None else "repeated" if check["fired"] else "cleared"
                else:
                    outcomes[id(entry)] = None
            if guard == "stop-sendback":
                next_stop = entry
            if rechecked(guard):
                next_check[guard] = entry
    return outcomes


def cmd_guards(args: argparse.Namespace) -> int:
    entries, since = read_guards(args.days)
    window = time.strftime("since %Y-%m-%d %H:%M", time.localtime(since))
    fires = [entry for entry in entries if counted(entry)]
    outcomes = guard_outcomes(entries)
    if args.guard:
        shown = [entry for entry in fires if entry["guard"] == args.guard][-args.recent :]
        for entry in shown:
            stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(entry["time"]))
            detail = json.dumps(entry["detail"], ensure_ascii=False) if "detail" in entry else ""
            print(f"{stamp}  {outcomes[id(entry)] or '-':9}  {entry['harness']:8}  {entry['worktree']}  {detail}")
        if not shown:
            print(f"no {args.guard} fires {window}")
        return 0
    print(f"Guard fires {window}. cleared: the next check passed or the finding was fixed.")
    print(f"{'guard':28} {'fires':>5} {'cleared':>8} {'repeated':>9} {'rejected':>9} {'pending':>8}")
    for guard in sorted({entry["guard"] for entry in fires}):
        own = [outcomes[id(entry)] for entry in fires if entry["guard"] == guard]
        counts = (
            ["-"] * 4
            if own[0] is None
            else [str(own.count(name)) for name in ("cleared", "repeated", "rejected", "pending")]
        )
        print(f"{guard:28} {len(own):>5} {counts[0]:>8} {counts[1]:>9} {counts[2]:>9} {counts[3]:>8}")
    if not fires:
        print("no guard fired")
    return 0


def cmd_guard_log(args: argparse.Namespace) -> int:
    """No worktree lock or task state: a mod's guard waits on this call."""
    log_guard(str(Path.cwd()), args.session or "unknown", args.harness, args.name, True, args.detail)
    return 0


BOARD_DAYS = 2
BOARD_ORDER = ("question", "blocked", "unfinished", "ready")


def age(seconds: float) -> str:
    seconds = max(0, int(seconds))
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        return f"{seconds // 3600}h"
    return f"{seconds // 86400}d"


def board_rows() -> list[dict]:
    cutoff = time.time() - BOARD_DAYS * 86400
    rows = []
    for state_path in sorted(root_dir().glob("*/state.json")):
        state = read_json(state_path, {})
        cards = read_json(state_path.parent / "cards.json", {})
        worktree = state.get("worktree") or state_path.parent.name
        prompts = state.get("prompts") or {}
        reports = state.get("reports") or {}
        for session in sorted(set(prompts) | set(reports)):
            prompted = prompts.get(session, 0)
            report = reports.get(session)
            # A turn that never ended (a killed session) stops counting as working after RECENT seconds.
            answered = prompted > (report["time"] if report else 0)
            working = answered and prompted >= time.time() - RECENT
            # A prompt that answered the last report and never ended a turn: the report is stale and the session gone quiet.
            if (answered and not working) or (not working and report["time"] < cutoff):
                continue
            card = cards.get(session) or {}
            if working:
                kind, detail, at = "working", "", prompted
            else:
                kind, detail, at = report["kind"], report["detail"], report["time"]
            rows.append(
                {
                    "kind": kind,
                    "detail": detail,
                    "time": at,
                    "worktree": worktree.replace(str(Path.home()), "~", 1),
                    "session": session,
                    "harness": (report or {}).get("harness") or (state.get("harnesses") or {}).get(session, "?"),
                    "goal": card.get("goal") or (report or {}).get("goal", ""),
                }
            )
    return rows


def cmd_board(args: argparse.Namespace) -> int:
    rows = board_rows()
    current = time.time()
    waiting = sorted(
        (row for row in rows if row["kind"] in BOARD_ORDER),
        key=lambda row: (BOARD_ORDER.index(row["kind"]), -row["time"]),
    )
    if waiting:
        print("Needs you")
        for row in waiting:
            text = row["detail"] if row["kind"] != "ready" else row["goal"]
            print(
                f"  {row['kind']:10} {row['worktree']}  {row['harness']} {row['session'][:8]}  "
                f"{age(current - row['time'])}  {text[:160]}"
            )
    else:
        print("Nothing needs you.")
    for kind, label in (("working", "Working"), ("replied", "Replied")):
        group = [row for row in rows if row["kind"] == kind]
        if group:
            listed = ", ".join(
                f"{row['worktree']} ({row['harness']}, {age(current - row['time'])})"
                for row in sorted(group, key=lambda row: -row["time"])
            )
            print(f"{label} · {len(group)}: {listed}")
    return 0


HANDOFF_TOPIC = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
HANDOFF_SOFT_LIMIT = 4096


def handoff_root() -> Path:
    override = os.environ.get("AGENT_HANDOFF_DIR")
    return Path(override) if override else Path.home() / ".local/share/agent-handoffs"


@contextmanager
def handoff_lock():
    directory = handoff_root()
    directory.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)


def handoff_name(value: str, what: str) -> str:
    if not HANDOFF_TOPIC.fullmatch(value):
        raise ValueError(f"invalid {what} {value!r}; use lowercase letters, digits, '.', '_', '-'")
    if what == "topic" and value.endswith(".prev"):
        raise ValueError("the .prev topic suffix is reserved for previous versions; use show --prev")
    return value


def handoff_dir(args: argparse.Namespace) -> Path:
    """One namespace per repo: the main checkout's basename, shared by its worktrees; outside Git, `global`."""
    repo = args.repo
    if not repo:
        common = git(Path.cwd(), "rev-parse", "--path-format=absolute", "--git-common-dir")
        path = Path(common.strip()) if common else None
        repo = ((path.parent if path.name == ".git" else path).name if path else "") or "global"
    slug = re.sub(r"[^a-z0-9._-]+", "-", repo.lower()).strip("-.") or "global"
    return handoff_root() / handoff_name(slug[:64], "repo")


def handoff_paths(args: argparse.Namespace, prev: bool = False) -> tuple[Path, Path]:
    directory = handoff_dir(args)
    stem = handoff_name(args.topic, "topic") + (".prev" if prev else "")
    return directory / f"{stem}.md", directory / f"{stem}.card.json"


def cmd_handoff_save(args: argparse.Namespace) -> int:
    body = sys.stdin.read()
    if not body.strip():
        raise ValueError("empty note on stdin; nothing saved")
    # The session is resolved before any file moves, so a refusal leaves the saved versions as they were.
    card = Task(Path.cwd(), args.session).card
    with handoff_lock():
        note, saved = handoff_paths(args)
        prev_note, prev_saved = handoff_paths(args, prev=True)
        note.parent.mkdir(parents=True, exist_ok=True)
        if note.exists():
            os.replace(note, prev_note)
            if saved.exists():
                os.replace(saved, prev_saved)
            else:
                prev_saved.unlink(missing_ok=True)
        fd, tmp = tempfile.mkstemp(dir=note.parent, prefix=f".{args.topic}.")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(body if body.endswith("\n") else body + "\n")
        os.replace(tmp, note)
        if card:
            write_json(saved, card)
        else:
            saved.unlink(missing_ok=True)
        size = note.stat().st_size
    if size > HANDOFF_SOFT_LIMIT:
        print(f",task: note is {size} bytes; keep it under {HANDOFF_SOFT_LIMIT}", file=sys.stderr)
    print(note)
    if not card:
        print(",task: this session has no card; the note was saved without one", file=sys.stderr)
    return 0


def read_handoff(note: Path, saved: Path) -> tuple[str, dict | None]:
    if not note.is_file():
        raise ValueError(f"no note at {note}")
    body = note.read_text(encoding="utf-8")
    card = read_json(saved, None)
    if card:
        body += "\nSaved task card:\n" + render(card) + "\n"
    return body, card


def cmd_handoff_show(args: argparse.Namespace) -> int:
    with handoff_lock():
        body, _ = read_handoff(*handoff_paths(args, prev=args.prev))
    sys.stdout.write(body)
    return 0


def cmd_handoff_list(args: argparse.Namespace) -> int:
    with handoff_lock():
        root = handoff_root()
        dirs = sorted(p for p in root.glob("*") if p.is_dir()) if args.all else [handoff_dir(args)]
        notes = [note for directory in dirs for note in directory.glob("*.md") if not note.name.endswith(".prev.md")]
        rows = []
        for note in sorted(notes, key=lambda p: p.stat().st_mtime, reverse=True):
            stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(note.stat().st_mtime))
            label = f"{note.parent.name}/{note.stem}" if args.all else note.stem
            rows.append(f"{stamp}  {label}")
    for row in rows:
        print(row)
    return 0


def cmd_handoff_resume(args: argparse.Namespace) -> int:
    task = Task(Path.cwd(), args.session)
    if task.card:
        raise ValueError(
            f"session {task.session_id} already has a card; finish or `,task card clear` it before resuming another task"
        )
    with handoff_lock():
        body, saved_card = read_handoff(*handoff_paths(args))
    sys.stdout.write(body)
    if not saved_card:
        print(f"\n,task: the note has no saved card; write one with `,task card set --session {task.session_id}`.")
        return 0
    card = saved_card
    card.update(session=task.session_id, updated=now())
    task.card = card
    task.save_card()
    print(f"\n,task: the card is now session {task.session_id}'s.")
    return 0


SESSION_HELP = "refuse unless this session wrote the card"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=",task", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    card = sub.add_parser("card", help="write, show, or clear the intent card").add_subparsers(
        dest="card", required=True
    )
    card_set = card.add_parser("set", help="save the card on stdin (Goal, Reading, Done when, Scope, Not doing)")
    card_set.add_argument("--session", help="harness session id (default: the session that last prompted here)")
    card_set.set_defaults(func=cmd_card_set)
    card_show = card.add_parser("show", help="print the card")
    card_show.add_argument("--json", action="store_true", help="print the stored JSON")
    card_show.add_argument("--session", help="print it only if this session wrote it")
    card_show.set_defaults(func=cmd_card_show)
    card_clear = card.add_parser("clear", help="drop this session's card and turn state")
    card_clear.add_argument("--session", help=SESSION_HELP)
    card_clear.set_defaults(func=cmd_card_clear)

    review = sub.add_parser(
        "review", help="checkpoint review acceptance and manage Verify baselines, fix diffs, and timers"
    )
    review.add_argument("--reason", help="user change or evidence justifying changed acceptance")
    review.add_argument("--session", help=SESSION_HELP)
    review_mode = review.add_mutually_exclusive_group()
    review_mode.add_argument("--round-start", action="store_true", help="start a timed Verify round and diff baseline")
    review_mode.add_argument(
        "--round-end", type=int, metavar="COUNT", help="record round findings count and print trend"
    )
    review_mode.add_argument("--fix-start", action="store_true", help="snapshot pre-fix files under /tmp")
    review_mode.add_argument(
        "--fix-diff", action="store_true", help="checkpoint acceptance and print diff -uN of fixes"
    )
    review_mode.add_argument("--save-baseline", action="store_true", help="save reviewed files to /tmp Verify baseline")
    review_mode.add_argument("--clean", action="store_true", help="remove this card's /tmp Verify directories")
    review.add_argument(
        "--blocked-review",
        action="append",
        default=[],
        metavar="PATH",
        help="path whose fix review was blocked (keeps earliest pre-fix baseline)",
    )
    review.add_argument("paths", nargs="*", help="worktree paths for --round-start, --fix-start, or --save-baseline")
    review.set_defaults(func=cmd_review)

    for name, func, label, help_text in (
        (
            "check",
            cmd_check,
            "--evidence",
            "mark a Done-when item met, with its verification evidence",
        ),
        (
            "block",
            cmd_block,
            "--reason",
            "mark a Done-when item blocked, with the blocker",
        ),
    ):
        item = sub.add_parser(name, help=help_text)
        item.add_argument("id", help="item id, e.g. D1")
        item.add_argument(label, required=True, dest=label.strip("-"))
        item.add_argument("--session", help=SESSION_HELP)
        item.set_defaults(func=func)
    reopen = sub.add_parser("reopen", help="mark a Done-when item open again")
    reopen.add_argument("id")
    reopen.add_argument("--session", help=SESSION_HELP)
    reopen.set_defaults(func=cmd_reopen)
    status = sub.add_parser("status", help="list open Done-when items (exit 1 while any is open)")
    status.add_argument("--session", help=SESSION_HELP)
    status.set_defaults(func=cmd_status)

    finding = sub.add_parser("finding", help="resolve a stored review finding").add_subparsers(required=True)
    close = finding.add_parser("resolve")
    close.add_argument("id")
    resolution = close.add_mutually_exclusive_group(required=True)
    resolution.add_argument("--fixed", help="evidence proving the fix")
    resolution.add_argument("--rejected", help="reason or evidence refuting the finding")
    close.add_argument("--session", help=SESSION_HELP)
    close.set_defaults(func=cmd_finding_resolve)

    scope = sub.add_parser("scope", help="extend or check the card's scope").add_subparsers(dest="scope", required=True)
    scope_add = scope.add_parser(
        "add", help="record a path the goal or a defect in the change's impact needs beyond the original scope"
    )
    scope_add.add_argument("path")
    scope_add.add_argument("--reason", required=True)
    scope_add.add_argument("--session", help=SESSION_HELP)
    scope_add.set_defaults(func=cmd_scope_add)
    scope_check = scope.add_parser("check", help="print paths outside the scope (exit 1 if any)")
    scope_check.add_argument("paths", nargs="+")
    scope_check.add_argument("--session", help=SESSION_HELP)
    scope_check.set_defaults(func=cmd_scope_check)

    correct = sub.add_parser("correct", help="record a user correction verbatim on the card and in the steering log")
    correct.add_argument("text")
    correct.add_argument("--harness", default="manual")
    correct.add_argument("--session", help=SESSION_HELP)
    correct.set_defaults(func=cmd_correct)

    pref = sub.add_parser("pref", help="lasting user preferences loaded into new sessions").add_subparsers(
        dest="pref", required=True
    )
    pref_add = pref.add_parser("add", help="save a preference for this repo (or --global)")
    pref_add.add_argument("text")
    pref_add.add_argument("--global", dest="glob", action="store_true", help="apply in every repo")
    pref_add.set_defaults(func=cmd_pref_add)
    pref.add_parser("list", help="print the preferences that apply here").set_defaults(func=cmd_pref_list)

    guards = sub.add_parser("guards", help="report each guard's fires and whether the next check passed")
    guards.add_argument("guard", nargs="?", help="list this guard's recent fires instead")
    guards.add_argument("--days", type=int, default=30)
    guards.add_argument("--recent", type=int, default=20, help="fires to list for one guard")
    guards.set_defaults(func=cmd_guards)
    guard = sub.add_parser("guard", help="log a guard fire from a harness mod").add_subparsers(
        dest="guard", required=True
    )
    guard_log = guard.add_parser("log", help="record that a guard fired")
    guard_log.add_argument("name", help="guard name, e.g. sop-guard:secret")
    guard_log.add_argument("--detail", help="what the guard fired on")
    guard_log.add_argument("--harness", default="manual")
    guard_log.add_argument("--session")
    guard_log.set_defaults(func=cmd_guard_log)

    board = sub.add_parser("board", help="list agent sessions across worktrees by what they wait on")
    board.set_defaults(func=cmd_board)

    handoff = sub.add_parser("handoff", help="save and resume a task across sessions and harnesses").add_subparsers(
        dest="handoff", required=True
    )
    for name, func, help_text in (
        ("save", cmd_handoff_save, "save the note on stdin as <topic>, with this session's card"),
        ("show", cmd_handoff_show, "print the note and its saved card"),
        ("resume", cmd_handoff_resume, "print the note and make its saved card this session's card"),
    ):
        command = handoff.add_parser(name, help=help_text)
        command.add_argument("topic")
        command.add_argument("--repo", help="repo namespace (default: the current Git repo, else 'global')")
        if name == "show":
            command.add_argument("--prev", action="store_true", help="print the previous version")
        else:
            command.add_argument("--session", help="harness session id (default: the session that last prompted here)")
        command.set_defaults(func=func)
    listing = handoff.add_parser("list", help="list notes, newest first")
    listing.add_argument("--repo", help="repo namespace (default: the current Git repo, else 'global')")
    listing.add_argument("--all", action="store_true", help="list notes across every repo")
    listing.set_defaults(func=cmd_handoff_list)

    report = sub.add_parser("steering", help="report the corrections logged by the hooks")
    report.add_argument("--days", type=int, default=7)
    report.add_argument("--recent", type=int, default=10, help="recent entries to print")
    report.set_defaults(func=cmd_steering_report)

    hook = sub.add_parser("hook", help="harness adapter entry point: JSON in, JSON out")
    hook.add_argument("event", choices=[*HOOKS, *NATIVE_HARNESSES])
    hook.add_argument("--harness", default="unknown")
    hook.add_argument("--input", help="JSON input (default: stdin)")
    hook.add_argument("--input-file", help="file holding the JSON input")
    hook.set_defaults(func=cmd_hook)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    # Atomic JSON replacement lets readers use a read-only store, including in sandboxes.
    if args.func in (
        cmd_card_show,
        cmd_status,
        cmd_scope_check,
        cmd_pref_list,
        cmd_steering_report,
        cmd_guards,
        cmd_board,
        cmd_guard_log,
    ):
        return args.func(args)
    if args.func in (cmd_handoff_show, cmd_handoff_list):
        try:
            return args.func(args)
        except ValueError as error:
            print(f",task: {error}", file=sys.stderr)
            return 1
    cwd = Path.cwd()
    if args.command == "hook":
        if args.input_file:
            raw = Path(args.input_file).read_text(encoding="utf-8")
        else:
            raw = args.input if args.input is not None else sys.stdin.read()
        try:
            args.data = json.loads(raw) if raw.strip() else {}
        except ValueError:
            args.data = {}
        if not isinstance(args.data, dict):
            args.data = {}
        cwd = Path(args.data.get("cwd") or cwd)
        if args.event == "antigravity":
            _maybe_offload_agy_tasks(args.data)
        if args.event == "claude":
            event_name = args.data.get("hook_event_name", "")
            session_id = str(args.data.get("session_id") or "")
            if event_name == "SessionEnd":
                tool_guards.end_session(session_id)
                print("{}")
                return 0
            if args.data.get("agent_id") is not None:
                tool_input = args.data.get("tool_input") or {}
                if not isinstance(tool_input, dict):
                    tool_input = {"command": str(tool_input)}
                tool_name = str(args.data.get("tool_name") or "").lower()
                raw_paths = [
                    tool_input[key]
                    for key in ("file_path", "path", "notebook_path")
                    if isinstance(tool_input.get(key), str) and tool_input[key]
                ]
                cmd = tool_input.get("command") if isinstance(tool_input.get("command"), str) else ""
                is_shell = tool_name in SHELL_TOOLS
                is_write = tool_name in WRITE_TOOLS
                where_str = str(worktree_root(cwd) or cwd)
                log_fn = lambda g, d: log_guard(where_str, session_id, "claude", g, True, d)
                if event_name == "PreToolUse":
                    deny = tool_guards.check_before(
                        session_id,
                        cwd,
                        is_shell=is_shell,
                        is_write=is_write,
                        command=cmd,
                        paths=raw_paths,
                        call_id=str(args.data.get("tool_use_id") or tool_name),
                        is_subagent=True,
                        log=log_fn,
                    )
                    out = native_output(event_name, "tool", {"deny": deny} if deny else {})
                elif event_name in ("PostToolUse", "PostToolUseFailure"):
                    notes = tool_guards.check_after(
                        session_id,
                        cwd,
                        is_shell=is_shell,
                        is_write=is_write,
                        paths=raw_paths,
                        call_id=str(args.data.get("tool_use_id") or tool_name),
                        is_subagent=True,
                        failed=event_name == "PostToolUseFailure",
                        log=log_fn,
                    )
                    out = native_output(event_name, "tool_after", {"note": "\n\n".join(notes)} if notes else {})
                else:
                    out = {}
                sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
                return 0
    directory = task_dir(cwd)
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".lock").open("a") as lock:
        if args.command == "hook":
            deadline = time.monotonic() + LOCK_WAIT
            while True:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() > deadline:
                        fallback_out = (
                            {"decision": "ask"}
                            if args.event == "antigravity"
                            and isinstance(getattr(args, "data", None), dict)
                            and args.data.get("hookEventName") == "PreToolUse"
                            else {}
                        )
                        print(json.dumps(fallback_out, ensure_ascii=False))
                        return 0
                    time.sleep(0.05)
        else:
            fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            return args.func(args)
        except (ValueError, OSError) as error:
            print(f",task: {error}", file=sys.stderr)
            return 1


if __name__ == "__main__":
    sys.exit(main())
