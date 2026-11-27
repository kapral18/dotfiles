"""Shared tool-use guards (`sop-guard` and `behavior-map-guard`) for `,task`."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

SOP_GUARD = "sop-guard"
BMAP_GUARD = "behavior-map-guard"

PASS_COMMANDS = frozenset(
    {
        "find",
        "search",
        "insert",
        "add",
        "edit",
        "rm",
        "remove",
        "delete",
        "mv",
        "rename",
        "cp",
        "copy",
        "git",
        "init",
        "help",
        "version",
    }
)
PASS_OUTPUT_COMMANDS = frozenset({"show", "ls", "list", "otp", "grep", "generate"})
ENV_FILE_RE = re.compile(r"^\.env(\.(?!(example|sample|template|dist)\Z)[\w-]+)*\Z")
HERDR_TEARDOWNS = frozenset(
    {
        "session stop",
        "session delete",
        "workspace close",
        "tab close",
        "pane close",
        "worktree remove",
        "server reload-config",
        "config reset-keys",
        "plugin unlink",
        "plugin uninstall",
        "plugin disable",
    }
)
ASSIGNMENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")

SCRATCH_RE = re.compile(r"^(/private)?/(tmp|var/folders)/")
DOCS_OR_TESTS_RE = re.compile(
    r"\.(md|mdx|rst)\Z|(^|/)(tests?|__tests__|spec)/|[._-](test|spec)\.[^/]+\Z|(^|/)test_[^/]+\Z"
)
WRITES_RE = re.compile(
    r"(?:^|[^0-9&<>])>(?!&)|\b(?:sed|perl)\b[^|;&\n]*(?:\s-[a-zA-Z0-9]*i|--in-place)"
    r"|\b(?:python3?|node|bun|deno|ruby|tee|mv|cp|touch|ln|patch|truncate|dd|chezmoi)\b"
    r"|\bgit\s+(?:apply|checkout|restore|stash|mv)\b"
)
FIND_CHUNK = 200

LogFire = Callable[[str, str], None]


def state_dir() -> Path:
    base = os.environ.get("TMPDIR") or tempfile.gettempdir()
    return Path(base) / "claude-guards"


def _safe(text: str) -> str:
    return re.sub(r"[^\w.-]", "_", text)


def session_path(guard: str, session: str, suffix: str) -> Path:
    return state_dir() / f"{guard}.{_safe(session)}.{suffix}"


def claim_once(guard: str, session: str, key: str) -> bool:
    directory = state_dir()
    directory.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]
    target = session_path(guard, session, f"{digest}.seen")
    try:
        fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        return True
    except OSError:
        return False


def end_session(session: str) -> None:
    directory = state_dir()
    if not directory.is_dir():
        return
    for guard in (SOP_GUARD, BMAP_GUARD):
        prefix = f"{guard}.{_safe(session)}."
        try:
            for item in directory.iterdir():
                if item.name.startswith(prefix):
                    item.unlink(missing_ok=True)
        except OSError:
            pass


def _run(argv: list[str], *, cwd: str | Path | None = None, timeout: float = 15.0) -> tuple[int, str]:
    try:
        done = subprocess.run(
            argv,
            cwd=str(cwd) if cwd is not None else None,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=timeout,
            check=False,
        )
        return done.returncode, done.stdout
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""


def _base(word: str | None) -> str:
    if not word:
        return ""
    return word.rsplit("/", 1)[-1]


def literal_invocations(source: str) -> list[list[str]] | None:
    """Split a shell command into literal argv lists joined by `;`, `&&`, `||`, or newline."""
    commands: list[list[str]] = []
    words: list[str] = []
    word: list[str] = []
    quote = ""
    started = False

    def finish() -> None:
        nonlocal started
        if started:
            words.append("".join(word))
        word.clear()
        started = False

    def end() -> None:
        finish()
        if words:
            commands.append(list(words))
        words.clear()

    i = 0
    length = len(source)
    while i < length:
        c = source[i]
        if quote == "'":
            if c == "'":
                quote = ""
            else:
                word.append(c)
            i += 1
            continue
        if c == "\\":
            i += 1
            if i >= length or source[i] in ("\n", "\r"):
                return None
            nxt = source[i]
            if quote == '"' and nxt not in '"\\$`':
                word.append("\\")
            word.append(nxt)
            started = True
            i += 1
            continue
        if c in ("$", "`"):
            return None
        if quote == '"':
            if c == '"':
                quote = ""
            else:
                word.append(c)
            i += 1
            continue
        if c in ("'", '"'):
            quote = c
            started = True
            i += 1
            continue
        if c in (" ", "\t"):
            finish()
            i += 1
            continue
        if c in (";", "\n"):
            end()
            i += 1
            continue
        if c in ("&", "|") and i + 1 < length and source[i + 1] == c:
            end()
            i += 2
            continue
        if c in "&|<>()#*?[]{}~\r":
            return None
        word.append(c)
        started = True
        i += 1

    if quote:
        return None
    end()
    if not commands or any(ASSIGNMENT_RE.match(cmd[0]) for cmd in commands if cmd):
        return None
    return commands


def _pass_output(args: list[str]) -> bool:
    sub = args[0] if args else ""
    if sub in PASS_COMMANDS:
        return False
    operands = args[1:] if sub in PASS_OUTPUT_COMMANDS else args
    if sub == "grep":
        pattern = operands[0] if operands else ""
        return (
            len(operands) == 1
            and (not pattern.startswith("-") or bool(re.match(r"^(?:-[ef].+|--(?:regexp|file)=.+)\Z", pattern)))
        ) or (len(operands) == 2 and operands[0] in ("-e", "--regexp", "-f", "--file"))
    flags = ("-n", "--no-symbols", "-q", "--qrcode", "-nq", "-qn") if sub == "generate" else ("-q", "--qrcode")
    if operands and operands[0] in flags:
        operands = operands[1:]
    return (
        bool(operands)
        and (operands[0] == "-" or not operands[0].startswith("-"))
        and (len(operands) == 1 or (sub == "generate" and len(operands) == 2 and operands[1].isdigit()))
    )


def _security_output(args: list[str]) -> bool:
    if not args:
        return False
    sub, rest = args[0], args[1:]
    if sub == "dump-keychain":
        return bool(rest) and rest[0] == "-d" and (len(rest) == 1 or (len(rest) == 2 and not rest[1].startswith("-")))
    if sub not in ("find-generic-password", "find-internet-password"):
        return False
    output = False
    i = 0
    while i < len(rest):
        if rest[i] in ("-w", "-g", "-wg", "-gw"):
            output = True
        elif rest[i] in ("-a", "-s") and i + 1 < len(rest):
            i += 1
        else:
            return False
        i += 1
    return output


def _op_output(args: list[str]) -> bool:
    command = args[2:] if args and args[0] in ("--account", "--config") else args
    if not command:
        return False
    if command[0] == "read":
        return len(command) == 2 and not command[1].startswith("-")
    if command[0] == "signin":
        return len(command) == 1 or (len(command) == 2 and command[1] == "--raw")
    if command[0] == "inject":
        return len(command) == 1 or (len(command) == 3 and command[1] in ("-i", "--in-file"))
    if len(command) < 3 or command[0] != "item" or command[1] != "get" or not command[2] or command[2].startswith("-"):
        return False
    return (
        len(command) == 4 and (bool(re.match(r"^--fields=.+\Z", command[3])) or command[3] in ("--reveal", "--otp"))
    ) or (len(command) == 5 and command[3] == "--fields")


def _secret_provider(name: str, args: list[str]) -> str | None:
    if name == "pass" and _pass_output(args):
        return "pass"
    if name == "security" and _security_output(args):
        return "security"
    if name == "op" and _op_output(args):
        return "op"
    if (
        name == "gh"
        and args[:2] == ["auth", "token"]
        and (len(args) == 2 or (len(args) == 4 and args[2] == "--hostname"))
    ):
        return "gh"
    if (
        name == "cat"
        and all(not arg.startswith("-") or (i == 0 and arg == "--") for i, arg in enumerate(args))
        and any(ENV_FILE_RE.match(_base(arg)) for arg in args)
    ):
        return "cat"
    return None


def _herdr_call(args: list[str]) -> tuple[list[str], bool]:
    session = ""
    words: list[str] = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg.startswith("--session="):
            session = arg[len("--session=") :]
        elif arg == "--session":
            i += 1
            session = args[i] if i < len(args) else ""
        elif arg in ("--machine", "--remote"):
            i += 1
        else:
            words.append(arg)
        i += 1
    return words, session != "" and session != "default"


def _check_sop_command(session: str, words: list[str], log: LogFire) -> str | None:
    if not words:
        return None
    word, args = words[0], words[1:]
    provider = _secret_provider(_base(word), args)
    if provider:
        log("sop-guard:secret", provider)
        return (
            f"{SOP_GUARD}: this matches a common secret-output command (~/AGENTS.md §5); "
            "use a secret reference, a consuming command, or pass -c. "
            "This is an accident-prevention check, not a security guarantee."
        )
    if _base(word) != "herdr":
        return None
    h_words, isolated = _herdr_call(args)
    sub = f"{h_words[0]} {h_words[1]}" if not isolated and len(h_words) >= 2 else None
    stops_default = (
        len(h_words) >= 2
        and f"{h_words[0]} {h_words[1]}" in ("session stop", "session delete")
        and ("default" in h_words[2:])
    )
    if sub == "server stop" or stops_default:
        log("sop-guard:herdr-server-stop", "herdr")
        return (
            f"{SOP_GUARD}: never stop the default herdr session (k-herdr server stop, session stop/delete default); "
            "it ends every pane the user has. Stop only a named --session server you created."
        )
    if sub and sub in HERDR_TEARDOWNS:
        if not claim_once(SOP_GUARD, session, f"herdr\0{sub}"):
            return None
        log("sop-guard:herdr-default-session", "herdr")
        return (
            f"{SOP_GUARD}: herdr {sub} without --session tears down the user's live session state (k-herdr). "
            "Retry only for a target you created or the user named, after verifying it."
        )
    return None


def path_endpoints(raw_path: str, cwd: Path | None = None) -> tuple[str, str]:
    """Return `(entry, resolved)` in POSIX order without calling `normpath` before `realpath`."""
    expanded = os.path.expanduser(raw_path)
    if os.path.isabs(expanded):
        full = expanded
    else:
        full = os.path.join(str(cwd) if cwd is not None else os.getcwd(), expanded)
    resolved = os.path.realpath(full)
    if full.endswith("/"):
        return resolved, resolved
    parent, base = os.path.split(full)
    if base in ("", ".", ".."):
        return resolved, resolved
    return os.path.join(os.path.realpath(parent), base), resolved


def _check_sop_edit(path: str, log: LogFire) -> str | None:
    if not path.startswith("/"):
        return None
    entry, resolved = path_endpoints(path)
    raw_home = str(Path.home())
    real_home = os.path.realpath(raw_home)
    home_candidates: list[tuple[str, str]] = []
    for cand in dict.fromkeys((entry, resolved)):
        if cand.startswith(f"{real_home}/"):
            home_candidates.append((cand, cand[len(real_home) + 1 :]))
        elif cand.startswith(f"{raw_home}/"):
            home_candidates.append((cand, cand[len(raw_home) + 1 :]))
    if not home_candidates:
        return None
    code, top = _run(["sh", "-c", 'git -C "$(chezmoi source-path)" rev-parse --show-toplevel'])
    top_prefixes: tuple[str, ...] = ()
    if code == 0 and top.strip():
        top_clean = top.strip().rstrip("/")
        top_real = os.path.realpath(top_clean).rstrip("/")
        top_prefixes = tuple(dict.fromkeys((f"{top_clean}/", f"{top_real}/")))
    eligible = [(cand, rel) for cand, rel in home_candidates if not cand.startswith(top_prefixes)]
    if not eligible:
        return None
    code, managed = _run(["chezmoi", "managed", "--path-style", "absolute", "--include", "files,symlinks"])
    if code != 0:
        return None
    managed_set = set(managed.splitlines())
    target: str | None = None
    for cand, rel in eligible:
        if cand in managed_set:
            target = cand
            break
        raw_cand = f"{raw_home}/{rel}"
        if raw_cand in managed_set:
            target = raw_cand
            break
    if target is None:
        return None
    _, source = _run(["chezmoi", "source-path", target])
    log("sop-guard:chezmoi-target", target)
    return (
        f"{SOP_GUARD}: {target} is managed by chezmoi (~/AGENTS.md §6). "
        f"Edit {source.strip() or 'its source'}, then run chezmoi apply --no-tty {target}."
    )


def _is_scratch(path: str) -> bool:
    if SCRATCH_RE.search(path):
        return True
    tmpdir = os.environ.get("TMPDIR")
    if tmpdir:
        for prefix in (tmpdir.rstrip("/") + "/", os.path.realpath(tmpdir).rstrip("/") + "/"):
            if path.startswith(prefix):
                return True
    return False


def _bmap_bin() -> str | None:
    candidate = Path.home() / "bin" / ",behavior-map"
    if candidate.is_file() and os.access(candidate, os.X_OK):
        return str(candidate)
    return shutil.which(",behavior-map")


def _unmapped_dirs(lines: list[str]) -> list[str]:
    for line in lines:
        if line.startswith("unmapped: "):
            return line[len("unmapped: ") :].split(", ")
    return []


def _touched_note(session: str, repo: str, lines: list[str]) -> str | None:
    items: list[str] = []
    for line in lines:
        match = re.match(r"^(entry|area) ([^:]+):", line)
        if match and claim_once(BMAP_GUARD, session, f"{repo}\0item\0{match[2]}"):
            items.append(match[2])
    if not items:
        return None
    return (
        f"behavior-map: this edit touches {', '.join(items)}. "
        "Read each with `,behavior-map show <id or area>` and keep those behaviors, "
        "or change them on purpose and update the entries (k-behavior-map skill)."
    )


def _locate(path: str) -> tuple[str, str, list[str]] | None:
    bmap = _bmap_bin()
    if not bmap:
        return None
    real_path = os.path.realpath(path)
    directory = os.path.dirname(real_path) or "/"
    while directory != "/" and not os.path.exists(directory):
        directory = os.path.dirname(directory) or "/"
    code, top = _run(["git", "rev-parse", "--show-toplevel"], cwd=directory)
    if code != 0 or not top.strip():
        return None
    repo = os.path.realpath(top.strip())
    code, out = _run([bmap, "affected", real_path], cwd=directory)
    if code != 0:
        return None
    prefix = repo.rstrip("/") + "/"
    relative = real_path[len(prefix) :] if real_path.startswith(prefix) else real_path
    return repo, relative, out.splitlines()


def _before_bmap_edit(session: str, path: str, log: LogFire) -> str | None:
    found = _locate(path)
    if not found:
        return None
    repo, relative, lines = found
    if DOCS_OR_TESTS_RE.search(relative):
        return None
    unmapped = [d for d in _unmapped_dirs(lines) if claim_once(BMAP_GUARD, session, f"{repo}\0dir\0{d}")]
    if not unmapped:
        return None
    log("behavior-map-guard:unmapped-edit", relative)
    return (
        f"{BMAP_GUARD}: {', '.join(unmapped)} in {repo} has no behavior-map area. "
        "Map it first: k-behavior-map skill, area init. "
        "For a file in the repo root or a shared directory, add it as a file anchor to the closest entry of an "
        "existing area instead; with no area yet, map the subsystem it serves first. "
        "Retry without a map only in a throwaway clone; this check stops a directory once per session."
    )


def _after_bmap_edit(session: str, path: str, log: LogFire) -> str | None:
    found = _locate(path)
    if not found:
        return None
    repo, relative, lines = found
    note = _touched_note(session, repo, lines)
    if note is None:
        return None
    log("behavior-map-guard:touched-entries", relative)
    return note


def _marker(session: str, call_id: str) -> Path:
    return session_path(BMAP_GUARD, session, f"{_safe(call_id or 'call')}.marker")


def _before_bmap_bash(session: str, call_id: str) -> None:
    mark = _marker(session, call_id)
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text("", encoding="utf-8")


def _after_bmap_bash(session: str, cwd: Path, call_id: str, log: LogFire) -> list[str]:
    mark = _marker(session, call_id)
    if not mark.exists():
        return []
    try:
        bmap = _bmap_bin()
        if not bmap:
            return []
        code, top = _run(["git", "rev-parse", "--show-toplevel"], cwd=cwd)
        repo = top.strip()
        if code != 0 or not repo or _is_scratch(f"{repo}/"):
            return []
        code, status = _run(
            ["git", "--no-optional-locks", "status", "--porcelain=v1", "-z", "--untracked-files=all"], cwd=repo
        )
        if code != 0:
            return []
        tokens = status.split("\0")
        dirty: list[str] = []
        i = 0
        while i < len(tokens):
            entry = tokens[i]
            if len(entry) >= 4:
                dirty.append(entry[3:])
                if entry[0] in "RC" or entry[1] in "RC":
                    i += 1
            i += 1
        files: list[str] = []
        for idx in range(0, len(dirty), FIND_CHUNK):
            chunk = [f"./{p}" for p in dirty[idx : idx + FIND_CHUNK]]
            _, found = _run(["find", *chunk, "-maxdepth", "0", "-cnewer", str(mark), "-print"], cwd=repo)
            files.extend(line[2:] for line in found.splitlines() if line)
        if not files:
            return []
        code, out = _run([bmap, "affected", "--", *files], cwd=repo)
        if code != 0:
            return []
        lines = out.splitlines()
        notes: list[str] = []
        code_dirs = {f[: f.rfind("/")] if "/" in f else "." for f in files if not DOCS_OR_TESTS_RE.search(f)}
        unmapped = [
            d
            for d in _unmapped_dirs(lines)
            if d in code_dirs and claim_once(BMAP_GUARD, session, f"{repo}\0noted\0{d}")
        ]
        if unmapped:
            log("behavior-map-guard:unmapped-shell", ", ".join(unmapped))
            notes.append(
                f"{BMAP_GUARD}: this command changed code in {', '.join(unmapped)} in {repo}, "
                "which has no behavior-map area. Map it now: k-behavior-map skill, area init. "
                "For a file in the repo root or a shared directory, add it as a file anchor to the closest entry "
                "of an existing area instead; with no area yet, map the subsystem it serves first."
            )
        touched = _touched_note(session, repo, lines)
        if touched is not None:
            notes.append(touched)
            log("behavior-map-guard:touched-entries", ", ".join(files))
        return notes
    finally:
        mark.unlink(missing_ok=True)


def _abs_path(cwd: Path, raw: str) -> str:
    expanded = os.path.expanduser(raw)
    return expanded if os.path.isabs(expanded) else os.path.join(str(cwd), expanded)


def check_before(
    session: str,
    cwd: Path,
    *,
    is_shell: bool,
    is_write: bool,
    command: str = "",
    paths: list[str] | tuple[str, ...] = (),
    call_id: str = "",
    is_subagent: bool = False,
    log: LogFire,
) -> str | None:
    if is_shell:
        if command:
            for words in literal_invocations(command) or ():
                deny = _check_sop_command(session, words, log)
                if deny:
                    return deny
            if not is_subagent and WRITES_RE.search(command):
                _before_bmap_bash(session, call_id)
        return None
    if not is_write:
        return None
    abs_paths = [_abs_path(cwd, p) for p in paths if p]
    for full in abs_paths:
        deny = _check_sop_edit(full, log)
        if deny:
            return deny
    for full in abs_paths:
        if not _is_scratch(full):
            deny = _before_bmap_edit(session, full, log)
            if deny:
                return deny
    return None


def check_after(
    session: str,
    cwd: Path,
    *,
    is_shell: bool,
    is_write: bool,
    paths: list[str] | tuple[str, ...] = (),
    call_id: str = "",
    is_subagent: bool = False,
    failed: bool = False,
    log: LogFire,
) -> list[str]:
    if is_shell:
        if is_subagent:
            return []
        return _after_bmap_bash(session, cwd, call_id, log)
    if not is_write or failed:
        return []
    notes: list[str] = []
    for raw in paths:
        if not raw:
            continue
        full = _abs_path(cwd, raw)
        if not _is_scratch(full):
            note = _after_bmap_edit(session, full, log)
            if note:
                notes.append(note)
    return notes
