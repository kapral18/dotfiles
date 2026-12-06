"""Shared tool-use guards (`sop-guard` and `behavior-map-guard`) for `,task`."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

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
PYTHON_BIN_RE = re.compile(r"^python3?(?:\.\d+)?\Z")
GREP_COMMANDS = frozenset({"grep", "egrep", "fgrep", "ggrep", "gegrep", "gfgrep"})
GREP_BOOL_SHORT = frozenset("abcEFGHhIiJLlMnOopPqRrSsTuUvwXxyZz")
GREP_VALUE_LONG = frozenset(
    {
        "after-context",
        "before-context",
        "binary-files",
        "devices",
        "exclude",
        "exclude-dir",
        "exclude-from",
        "group-separator",
        "include",
        "include-dir",
        "label",
        "max-count",
    }
)
GREP_BOOL_LONG = frozenset(
    {
        "basic-regexp",
        "binary",
        "byte-offset",
        "count",
        "extended-regexp",
        "files-with-matches",
        "files-without-match",
        "fixed-strings",
        "ignore-case",
        "initial-tab",
        "invert-match",
        "line-buffered",
        "line-number",
        "line-regexp",
        "no-filename",
        "no-group-separator",
        "no-ignore-case",
        "no-messages",
        "null",
        "null-data",
        "only-matching",
        "perl-regexp",
        "quiet",
        "silent",
        "text",
        "unix-byte-offsets",
        "with-filename",
        "word-regexp",
    }
)
OPAQUE_HEADS = frozenset(
    {
        "!",
        ".",
        "builtin",
        "case",
        "chdir",
        "command",
        "coproc",
        "do",
        "done",
        "elif",
        "else",
        "esac",
        "eval",
        "fi",
        "for",
        "foreach",
        "function",
        "if",
        "nocorrect",
        "noglob",
        "repeat",
        "select",
        "source",
        "then",
        "time",
        "until",
        "while",
    }
)
CD_FLAGS = frozenset({"-L", "-P", "-e", "-@"})
GIT_VALUE_FLAGS = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source"})
GIT_BOOL_FLAGS = frozenset(
    {
        "-p",
        "--paginate",
        "-P",
        "--no-pager",
        "--no-replace-objects",
        "--bare",
        "--no-optional-locks",
        "--literal-pathspecs",
        "--glob-pathspecs",
        "--noglob-pathspecs",
        "--icase-pathspecs",
        "--no-lazy-fetch",
        "--no-advice",
    }
)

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


def literal_clauses(source: str) -> list[tuple[list[str], str]] | None:
    """Split a shell command into `(argv, op_after)` clauses joined by `;`, `&&`, `||`, or newline."""
    clauses: list[tuple[list[str], str]] = []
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

    def end(op: str) -> None:
        finish()
        if words:
            clauses.append((list(words), op))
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
            end(c)
            i += 1
            continue
        if c in ("&", "|") and i + 1 < length and source[i + 1] == c:
            end(c + c)
            i += 2
            continue
        if c == "~" and word and word[-1] not in ("=", ":"):
            word.append(c)
            i += 1
            continue
        if c == "{" and i > 0 and source[i - 1] == "@":
            j = i + 1
            while j < length and source[j] not in " \t\n\r'\"\\$`&|<>()#*?[]{}~,;":
                j += 1
            if j > i + 1 and j < length and source[j] == "}" and ".." not in source[i + 1 : j]:
                word.append(source[i : j + 1])
                i = j + 1
                continue
            return None
        if c in "&|<>()#*?[]{}~\r":
            return None
        word.append(c)
        started = True
        i += 1

    if quote:
        return None
    end("")
    if not clauses or any(ASSIGNMENT_RE.match(cmd[0]) or cmd[0] in OPAQUE_HEADS for cmd, _ in clauses if cmd):
        return None
    return clauses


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


def _git_subcommand(args: list[str]) -> tuple[str, list[str]] | None:
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("-h", "--help", "-v", "--version"):
            return None
        if not arg.startswith("-") or arg == "-":
            return arg, args[i + 1 :]
        if arg in GIT_VALUE_FLAGS:
            i += 2
            if i > len(args):
                return None
            continue
        if arg.startswith("--") and "=" in arg:
            opt = arg.split("=", 1)[0]
            if opt in GIT_VALUE_FLAGS or opt == "--exec-path":
                i += 1
                continue
            return None
        if arg in GIT_BOOL_FLAGS:
            i += 1
            continue
        return None
    return None


def _split_git_opts(args: list[str]) -> tuple[list[str], list[str]]:
    for idx, arg in enumerate(args):
        if arg in ("--", "--end-of-options"):
            return args[:idx], args[idx + 1 :]
    return args, []


def _git_long_opt(arg: str, options: tuple[str, ...]) -> str | None:
    if not arg.startswith("--") or len(arg) < 3 or arg == "--no-":
        return None
    if arg in options:
        return arg
    matches = [opt for opt in options if opt.startswith(arg)]
    return matches[0] if len(matches) == 1 else None


def _git_remote_url_output(args: list[str]) -> bool:
    parsed = _git_subcommand(args)
    if parsed is None or parsed[0] != "remote":
        return False
    head, tail = _split_git_opts(parsed[1])
    if "-h" in head or "--help" in head:
        return False
    verbose = False
    sub2 = ""
    sub2_idx = len(head)
    for idx, arg in enumerate(head):
        if arg.startswith("-") and not arg.startswith("--") and len(arg) > 1 and set(arg[1:]) <= {"v"}:
            verbose = True
        elif (opt := _git_long_opt(arg, ("--verbose", "--no-verbose"))) is not None:
            verbose = opt == "--verbose"
        elif arg.startswith("-"):
            return False
        else:
            sub2 = arg
            sub2_idx = idx
            break
    if sub2 == "":
        return verbose and not tail
    after = head[sub2_idx + 1 :]
    if sub2 == "get-url":
        get_url_opts = ("--push", "--no-push", "--all", "--no-all")
        return all(
            arg == "-" or not arg.startswith("-") or _git_long_opt(arg, get_url_opts) is not None for arg in after
        )
    if sub2 == "show":
        has_operand = bool(tail)
        for arg in after:
            if arg.startswith("-") and arg != "-":
                if not arg.startswith("--") and len(arg) > 1 and set(arg[1:]) <= {"n"}:
                    continue
                return False
            has_operand = True
        return verbose or has_operand
    return False


def _git_destructive(args: list[str]) -> tuple[str, bool] | None:
    parsed = _git_subcommand(args)
    if parsed is None:
        return None
    sub, rest = parsed
    head, _ = _split_git_opts(rest)
    if "-h" in head or "--help" in head:
        return None
    if sub == "stash" and head[:1] in (["drop"], ["clear"]):
        return f"stash {head[0]}", True
    if sub == "reset" and any(_git_long_opt(arg, ("--hard",)) == "--hard" for arg in head):
        return "reset --hard", False
    return None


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
    if name == "git" and _git_remote_url_output(args):
        return "git-remote"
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


def _timeout_takes_value(word: str) -> bool:
    if word.startswith("--"):
        name = word[2:]
        return bool(name) and "=" not in name and any(opt.startswith(name) for opt in ("kill-after", "signal"))
    for idx, ch in enumerate(word[1:], start=1):
        if ch in ("k", "s"):
            return idx == len(word) - 1
    return False


def _unwrap_timeout(words: list[str]) -> list[str]:
    while words and _base(words[0]) in ("timeout", "gtimeout"):
        i = 1
        while i < len(words) and words[i].startswith("-") and words[i] != "-":
            if words[i] in ("--help", "--version"):
                return []
            if words[i] == "--":
                i += 1
                break
            if _timeout_takes_value(words[i]):
                i += 1
            i += 1
        words = words[i + 1 :] if i + 1 < len(words) else []
    return words


def _is_shell_grep_on_files(name: str, args: list[str]) -> bool:
    if name not in GREP_COMMANDS:
        return False
    has_pattern = False
    recursive = False
    operands: list[str] = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            operands.extend(args[i + 1 :])
            break
        if arg.startswith("--"):
            opt, eq, val = arg[2:].partition("=")
            if opt in ("help", "version"):
                return False
            if opt in ("recursive", "dereference-recursive"):
                if eq:
                    return False
                recursive = True
            elif opt in ("regexp", "file"):
                has_pattern = True
                if not eq:
                    i += 1
                    if i >= len(args):
                        return False
            elif opt == "directories":
                if not eq:
                    i += 1
                    if i >= len(args):
                        return False
                    val = args[i]
                recursive = val == "recurse"
            elif opt in GREP_VALUE_LONG:
                if not eq:
                    i += 1
                    if i >= len(args):
                        return False
            elif opt == "context":
                if not eq and i + 1 < len(args) and args[i + 1].isdigit():
                    i += 1
            elif opt in ("color", "colour"):
                pass
            elif opt in GREP_BOOL_LONG:
                if eq:
                    return False
            else:
                return False
        elif arg.startswith("-") and arg != "-":
            cluster = arg[1:]
            for j, ch in enumerate(cluster):
                if ch == "V":
                    return False
                if ch in ("r", "R"):
                    recursive = True
                elif ch in ("e", "f"):
                    has_pattern = True
                    if j + 1 >= len(cluster):
                        i += 1
                        if i >= len(args):
                            return False
                    break
                elif ch in ("A", "B", "d", "D", "m"):
                    if j + 1 < len(cluster):
                        val = cluster[j + 1 :]
                    else:
                        i += 1
                        if i >= len(args):
                            return False
                        val = args[i]
                    if ch == "d":
                        recursive = val == "recurse"
                    break
                elif ch == "C":
                    if j + 1 >= len(cluster) and i + 1 < len(args) and args[i + 1].isdigit():
                        i += 1
                    break
                elif ch not in GREP_BOOL_SHORT:
                    return False
        else:
            operands.append(arg)
        i += 1
    files = operands if has_pattern else operands[1:]
    if files:
        return any(f != "-" for f in files)
    return recursive and (has_pattern or bool(operands))


def _resolve_dir(base: Path | None, raw: str) -> Path | None:
    if os.path.isabs(raw):
        return Path(raw)
    if base is None:
        return None
    return base / raw


def _next_cwd(cur_cwd: Path | None, words: list[str]) -> Path | None:
    if not words:
        return cur_cwd
    if words[0] in ("pushd", "popd"):
        return None
    if words[0] != "cd":
        return cur_cwd
    mode = ""
    i = 1
    while i < len(words) and words[i].startswith("-") and words[i] != "-":
        if words[i] == "--":
            i += 1
            break
        if words[i] in CD_FLAGS:
            if words[i] in ("-L", "-P"):
                mode = words[i]
            i += 1
            continue
        return None
    rest = words[i:]
    if not rest:
        return Path.home()
    if len(rest) > 1 or rest[0] == "-":
        return None
    target = _resolve_dir(cur_cwd, rest[0])
    if target is None:
        return None
    raw = str(target)
    physical = os.path.realpath(raw)
    if mode == "-P":
        return Path(physical)
    logical = os.path.normpath(raw)
    if logical.startswith("//"):
        logical = "/" + logical.lstrip("/")
    return Path(logical) if os.path.realpath(logical) == physical else None


def _join_cwd(left: Path | None, right: Path | None) -> Path | None:
    return left if left == right else None


def _advance_cwd(
    cur_cwd: Path | None,
    ok_cwd: Path | None,
    fail_cwd: Path | None,
    prev_op: str,
    words: list[str],
    op_after: str,
) -> tuple[Path | None, Path | None, Path | None]:
    c_ok = _next_cwd(cur_cwd, words)
    c_fail = cur_cwd
    if prev_op == "&&":
        ok_cwd, fail_cwd = c_ok, _join_cwd(fail_cwd, c_fail)
    elif prev_op == "||":
        ok_cwd, fail_cwd = _join_cwd(ok_cwd, c_ok), c_fail
    else:
        ok_cwd, fail_cwd = c_ok, c_fail
    if op_after == "&&":
        return ok_cwd, ok_cwd, fail_cwd
    if op_after == "||":
        return fail_cwd, ok_cwd, fail_cwd
    next_cwd = c_ok if prev_op not in ("&&", "||") else _join_cwd(ok_cwd, fail_cwd)
    return next_cwd, next_cwd, next_cwd


def _script_repo_dir(cur_cwd: Path | None, raw: str, parent_name: str) -> Path | None:
    target = _resolve_dir(cur_cwd, raw)
    if target is None:
        return None
    resolved = Path(os.path.realpath(str(target)))
    return resolved.parent.parent if resolved.parent.name == parent_name else None


def _reserved_dotfiles_dir(words: list[str], cur_cwd: Path | None) -> Path | None:
    word, args = words[0], words[1:]
    command = _base(word)
    if command == "make":
        make_dir = cur_cwd
        reserved = False
        i = 0
        while i < len(args):
            arg = args[i]
            if arg == "--":
                if any(target in ("test", "check-full") for target in args[i + 1 :]):
                    reserved = True
                break
            if arg in ("-C", "--directory"):
                i += 1
                if i >= len(args):
                    return None
                make_dir = _resolve_dir(make_dir, args[i])
            elif arg.startswith("-C"):
                make_dir = _resolve_dir(make_dir, arg[2:])
            elif arg.startswith("--directory="):
                make_dir = _resolve_dir(make_dir, arg[len("--directory=") :])
            elif arg.startswith("-"):
                return None
            elif arg in ("test", "check-full"):
                reserved = True
            i += 1
        return make_dir if reserved else None
    if "/" in word and command == "check" and "--full" in args:
        return _script_repo_dir(cur_cwd, word, "bin")
    if "/" in word and command == "test_runner.py":
        return _script_repo_dir(cur_cwd, word, "scripts")
    script_at: int | None = None
    if PYTHON_BIN_RE.match(command):
        script_at = 1 if args[:1] == ["-u"] else 0
    elif command == "uv" and args[:1] == ["run"]:
        script_at = 1
        if script_at < len(args) and PYTHON_BIN_RE.match(_base(args[script_at])):
            script_at += 1
            if script_at < len(args) and args[script_at] == "-u":
                script_at += 1
    if script_at is None or script_at >= len(args):
        return None
    script = args[script_at]
    if script.startswith("-"):
        return None
    script_base = _base(script)
    if script_base != "test_runner.py" and not (script_base == "check.py" and "--full" in args[script_at + 1 :]):
        return None
    return _script_repo_dir(cur_cwd, script, "scripts")


def _chezmoi_source_tops() -> tuple[tuple[str, ...], str | None]:
    code, src = _run(["chezmoi", "source-path"])
    if code != 0 or not src.strip():
        return (), None
    src_dir = src.strip()
    code, top = _run(["git", "-C", src_dir, "rev-parse", "--show-toplevel"])
    if code != 0 or not top.strip():
        return (), None
    top_clean = top.strip().rstrip("/") or "/"
    top_real = os.path.realpath(top_clean).rstrip("/") or "/"
    return tuple(dict.fromkeys((top_clean, top_real))), src_dir


def _git_common_dir(directory: str) -> str | None:
    code, common = _run(["git", "-C", directory, "rev-parse", "--git-common-dir"])
    if code != 0 or not common.strip():
        return None
    return os.path.realpath(os.path.join(directory, common.strip()))


def _dir_in_tops(cand: str, tops: tuple[str, ...]) -> bool:
    for top in tops:
        if top == "/" or cand == top or cand.startswith(f"{top}/"):
            return True
    return False


def _is_chezmoi_repo(directory: Path) -> bool:
    tops, src_dir = _chezmoi_source_tops()
    if not tops:
        return False
    real = os.path.realpath(str(directory)).rstrip("/") or "/"
    if _dir_in_tops(real, tops):
        return True
    if src_dir is None:
        return False
    probe = real
    while probe != "/" and not os.path.exists(probe):
        probe = os.path.dirname(probe) or "/"
    if not os.path.isdir(probe):
        return False
    src_common = _git_common_dir(src_dir)
    return src_common is not None and _git_common_dir(probe) == src_common


def _check_sop_command(session: str, words: list[str], cur_cwd: Path | None, log: LogFire) -> str | None:
    words = _unwrap_timeout(words)
    if not words:
        return None
    word, args = words[0], words[1:]
    name = _base(word)
    provider = _secret_provider(name, args)
    if provider:
        log("sop-guard:secret", provider)
        return (
            f"{SOP_GUARD}: this matches a common secret-output command (~/AGENTS.md §5); "
            "use a secret reference, a consuming command, or pass -c. "
            "This is an accident-prevention check, not a security guarantee."
        )
    if _is_shell_grep_on_files(name, args):
        log("sop-guard:shell-grep", name)
        return f"{SOP_GUARD}: use harness search tools or scoped rg instead of shell {name} on files (~/AGENTS.md §6)."
    reserved_dir = _reserved_dotfiles_dir(words, cur_cwd)
    if reserved_dir is not None and _is_chezmoi_repo(reserved_dir):
        log("sop-guard:dotfiles-reserved-check", name)
        return (
            f"{SOP_GUARD}: make check-full, make test, bin/check --full, scripts/test_runner.py, "
            "and scripts/check.py --full are reserved for the human in this dotfiles repo. Run make check."
        )
    if name == "git":
        destructive = _git_destructive(args)
        if destructive is not None:
            kind, hard = destructive
            if hard:
                log("sop-guard:destructive-git", kind)
                return f"{SOP_GUARD}: never run git {kind} (~/AGENTS.md §3 step 7, k-cleanup)."
            if not claim_once(SOP_GUARD, session, f"git\0{kind}"):
                return None
            log("sop-guard:destructive-git", kind)
            return (
                f"{SOP_GUARD}: never run git {kind} for cleanup or stash recovery (~/AGENTS.md §3 step 7). "
                "Retry only if the user explicitly requested git reset --hard."
            )
    if name != "herdr":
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


def _managed_config_target(eligible: list[tuple[str, str]], raw_home: str) -> tuple[str, str, Path] | None:
    state_home = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    manifest = Path(state_home) / "chezmoi" / "managed_configs.tsv"
    try:
        lines = manifest.read_text(encoding="utf-8", errors="surrogateescape").splitlines()
    except OSError:
        return None
    by_path: dict[str, str] = {}
    for line in lines:
        entry = line.split("\t", 1)[0]
        if not entry:
            continue
        by_path.setdefault(entry, entry)
        by_path.setdefault(os.path.realpath(entry), entry)
    for cand, rel in eligible:
        for key in (cand, f"{raw_home}/{rel}"):
            if key in by_path:
                return by_path[key], rel, manifest
    return None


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
    tops, _ = _chezmoi_source_tops()
    eligible = [(cand, rel) for cand, rel in home_candidates if not _dir_in_tops(cand, tops)]
    if not eligible:
        return None
    code, managed = _run(["chezmoi", "managed", "--path-style", "absolute", "--include", "files,symlinks"])
    if code == 0:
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
        if target is not None:
            _, source = _run(["chezmoi", "source-path", target])
            log("sop-guard:chezmoi-target", target)
            return (
                f"{SOP_GUARD}: {target} is managed by chezmoi (~/AGENTS.md §6). "
                f"Edit {source.strip() or 'its source'}, then run chezmoi apply --no-tty {target}."
            )
    script_managed = _managed_config_target(eligible, raw_home)
    if script_managed is None:
        return None
    manifest_target, rel, manifest = script_managed
    log("sop-guard:managed-config", manifest_target)
    hint = " Put machine-local Claude settings in ~/.claude.local.json." if rel == ".claude/settings.json" else ""
    return (
        f"{SOP_GUARD}: {manifest_target} is overwritten by chezmoi run scripts (listed in {manifest}). "
        f"Edit its script input under home/ (search home/.chezmoiscripts/), then run chezmoi apply --no-tty.{hint}"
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
    relative = real_path.removeprefix(prefix)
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
            cur_cwd: Path | None = cwd
            ok_cwd: Path | None = cwd
            fail_cwd: Path | None = cwd
            prev_op = ""
            for words, op_after in literal_clauses(command) or ():
                deny = _check_sop_command(session, words, cur_cwd, log)
                if deny:
                    return deny
                cur_cwd, ok_cwd, fail_cwd = _advance_cwd(cur_cwd, ok_cwd, fail_cwd, prev_op, words, op_after)
                prev_op = op_after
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
