#!/usr/bin/env python3
"""Verify agent markdown view-size bounds and repo-owned skill contracts.

The strictest harness view tool truncates files larger than 20 KB (20480
bytes), so an always-on SOP or a skill's "load this reference" pointer to an
oversized file breaks mid-flow. ``home/readonly_AGENTS.md`` and every
non-``SKILL.md`` markdown file under ``home/exact_dot_agents/`` must stay under
that bound; approaching it is a sprawl signal — split or disclose sections
behind pointers instead of trimming qualifiers (see `k-writing-great-skills`).

``SKILL.md`` files are exempt from the byte cap (harnesses deliver them through
skill loaders), but every skill under ``home/exact_dot_agents/exact_skills/``
must use ``exact_k-<name>/readonly_SKILL.md``, matching frontmatter ``name``,
non-empty YAML 1.2 string ``description`` (parsed via ``Bun.YAML.parse``),
optional ``tool_version`` matching ``<binary> <version>``, unique deployed
paths, and resolvable full ``~/.agents/skills/...`` links (including
``includeTemplate`` bodies and ``home/readonly_AGENTS.md`` links; relative
``references/...`` links in repo-owned skills are rejected even when
resolvable).

Usage:
    verify_agent_file_sizes.py [REPO_ROOT]

Exit status is non-zero on any view-size breach or skill contract violation.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_BYTES = 20480
WARN_BYTES = 18432
AGENT_TREE = Path("home/exact_dot_agents")
GLOBAL_SOP = Path("home/readonly_AGENTS.md")
# chezmoi attribute prefixes that may precede the deployed basename.
NAME_PREFIXES = ("readonly_", "private_", "executable_")
NON_DEPLOYED_LEAF_PREFIXES = (".", "remove_", "run_")
EXTERNAL_DIR_PREFIXES = ("external_", "remove_external_")
FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n([\s\S]*?\r?\n)?---[ \t]*(?:\r?\n|\Z)")
GO_TEMPLATE_COMMENT_RE = re.compile(r"\{\{-?\s*/\*.*?\*/\s*-?\}\}", re.DOTALL)
DEPLOYED_SKILL_REF_RE = re.compile(
    r"~/\.agents/skills/(k-[a-z0-9-]+)/([A-Za-z0-9_./-]+\.(?:md|py|sh|html)(?:\.[A-Za-z0-9_-]+)*)(?![A-Za-z0-9_-])"
)
LOCAL_REF_RE = re.compile(
    r"(?<![A-Za-z0-9_./-])(?:\./)?references/([A-Za-z0-9_./-]+\.(?:md|py|sh|html)(?:\.[A-Za-z0-9_-]+)*)(?![A-Za-z0-9_-])"
)
TEMPLATE_INCLUDE_RE = re.compile(r'\{\{-?\s*includeTemplate\s+"([^"]+)"[^}]*\}\}')
BUN_YAML_SCRIPT = r"""
const docs = JSON.parse(await Bun.stdin.text());
const out = docs.map((raw) => {
  try {
    const parsed = Bun.YAML.parse(raw);
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
      return { error: "frontmatter must be a YAML mapping" };
    }
    return {
      name: typeof parsed.name === "string" && parsed.name.trim().length > 0 ? parsed.name : null,
      hasDescription: typeof parsed.description === "string" && parsed.description.trim().length > 0,
      badToolVersion:
        "tool_version" in parsed &&
        (typeof parsed.tool_version !== "string" || !/^\S+\s+\S+/.test(parsed.tool_version.trim())),
    };
  } catch (err) {
    return { error: `invalid YAML frontmatter: ${err?.message ?? err}` };
  }
});
console.log(JSON.stringify(out));
""".strip()


def deployed_basename(path: Path) -> str:
    name = path.name
    for prefix in NAME_PREFIXES:
        name = name.removeprefix(prefix)
    return name


def _gated_files(repo_root: Path) -> list[Path]:
    files: list[Path] = []
    sop = repo_root / GLOBAL_SOP
    if sop.is_file():
        files.append(sop)
    agent_dir = repo_root / AGENT_TREE
    if agent_dir.is_dir():
        for path in sorted(agent_dir.rglob("*.md")):
            if deployed_basename(path) != "SKILL.md":
                files.append(path)
    return files


def oversized_files(repo_root: Path) -> list[tuple[Path, int]]:
    """Return (path, size) for every gated agent markdown file at/over the bound."""
    offenders: list[tuple[Path, int]] = []
    for path in _gated_files(repo_root):
        size = path.stat().st_size
        if size >= MAX_BYTES:
            offenders.append((path.relative_to(repo_root), size))
    return offenders


def warning_files(repo_root: Path) -> list[tuple[Path, int]]:
    """Return (path, size) for every gated file inside the warning band."""
    warnings: list[tuple[Path, int]] = []
    for path in _gated_files(repo_root):
        size = path.stat().st_size
        if WARN_BYTES <= size < MAX_BYTES:
            warnings.append((path.relative_to(repo_root), size))
    return warnings


def chezmoi_target_paths(source_root: Path, entries: list[Path]) -> tuple[list[str] | None, str | None]:
    """Resolve source entries under ``source_root`` to deployed POSIX paths via ``chezmoi target-path``."""
    if not entries:
        return [], None
    chezmoi = shutil.which("chezmoi")
    if chezmoi is None:
        return None, "chezmoi is required to resolve deployed paths"
    src = source_root.resolve()
    raw_args: list[str] = []
    for entry in entries:
        rel = entry.relative_to(source_root)
        arg = str(src / rel)
        if "\n" in arg or "\r" in arg:
            return None, f"source path contains newline: {rel!r}"
        raw_args.append(arg)
    with tempfile.TemporaryDirectory(prefix="chezmoi-target-") as tmp:
        tmp_path = Path(tmp).resolve()
        dst = tmp_path / "dst"
        dst.mkdir()
        cfg = tmp_path / "empty.toml"
        cfg.write_text("", encoding="utf-8")
        try:
            done = subprocess.run(
                [
                    chezmoi,
                    "--source",
                    str(src),
                    "--destination",
                    str(dst),
                    "--config",
                    str(cfg),
                    "target-path",
                    "--",
                    *raw_args,
                ],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return None, f"failed to run chezmoi target-path: {exc}"
    if done.returncode != 0:
        detail = (done.stderr or done.stdout).strip() or f"exit {done.returncode}"
        return None, f"chezmoi target-path failed: {detail}"
    lines = done.stdout.splitlines()
    if len(lines) != len(entries):
        return None, f"chezmoi target-path returned {len(lines)} path(s) for {len(entries)} input(s)"
    try:
        return [Path(line).relative_to(dst).as_posix() for line in lines], None
    except ValueError as exc:
        return None, f"unexpected chezmoi target-path output: {exc}"


def _index_deployed_files(
    skills_dir: Path, repo_root: Path, errors: list[str]
) -> tuple[dict[str, set[str]], dict[str, list[tuple[Path, bool, str]]]] | None:
    entries: list[tuple[str, Path, Path, tuple[str, ...]]] = []
    skill_names: list[str] = []
    for skill_dir in sorted(skills_dir.iterdir()):
        if not skill_dir.is_dir() or not skill_dir.name.startswith("exact_k-"):
            continue
        skill_name = skill_dir.name.removeprefix("exact_")
        skill_names.append(skill_name)
        for item in sorted(skill_dir.rglob("*")):
            if item.is_dir() and not item.is_symlink():
                continue
            rel_parts = item.relative_to(skill_dir).parts
            ext_idx = next((i for i, part in enumerate(rel_parts[:-1]) if part.startswith(EXTERNAL_DIR_PREFIXES)), None)
            checked = rel_parts if ext_idx is None else rel_parts[: ext_idx + 1]
            if any(part.startswith(".") for part in checked):
                continue
            if ext_idx is not None:
                target_entry = skill_dir.joinpath(*rel_parts[: ext_idx + 1])
                tail = rel_parts[ext_idx + 1 :]
            else:
                if item.name.startswith(NON_DEPLOYED_LEAF_PREFIXES):
                    continue
                target_entry = item
                tail = ()
            entries.append((skill_name, item, target_entry, tail))
    unique_targets = list(dict.fromkeys(target_entry for _, _, target_entry, _ in entries))
    resolved, err = chezmoi_target_paths(skills_dir, unique_targets)
    if err is not None or resolved is None:
        errors.append(f"{skills_dir.relative_to(repo_root)}: {err}")
        return None
    target_map = dict(zip(unique_targets, resolved))
    seen_by_skill: dict[str, dict[str, Path]] = {name: {} for name in skill_names}
    docs_by_skill: dict[str, list[tuple[Path, bool, str]]] = {name: [] for name in skill_names}
    for skill_name, item, target_entry, tail in entries:
        is_external = bool(tail)
        full_target = "/".join((target_map[target_entry], *tail)) if is_external else target_map[target_entry]
        prefix = f"{skill_name}/"
        deployed = full_target.removeprefix(prefix)
        seen = seen_by_skill[skill_name]
        if deployed in seen:
            errors.append(
                f"{item.relative_to(repo_root)}: duplicate deployed path {deployed} "
                f"(conflicts with {seen[deployed].relative_to(repo_root)})"
            )
        else:
            seen[deployed] = item
        docs_by_skill[skill_name].append((item, is_external, deployed))
    return {name: set(seen) for name, seen in seen_by_skill.items()}, docs_by_skill


def _parse_frontmatter_batch(raw_docs: list[str]) -> list[dict[str, object]]:
    if not raw_docs:
        return []
    bun = shutil.which("bun")
    if bun is None:
        return [{"error": "bun is required to validate YAML frontmatter"} for _ in raw_docs]
    try:
        done = subprocess.run(
            [bun, "-e", BUN_YAML_SCRIPT],
            input=json.dumps(raw_docs),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [{"error": f"failed to run bun YAML parser: {exc}"} for _ in raw_docs]
    if done.returncode != 0:
        detail = (done.stderr or done.stdout).strip() or f"exit {done.returncode}"
        return [{"error": f"bun YAML parser failed: {detail}"} for _ in raw_docs]
    return json.loads(done.stdout)


def _check_skill_links(
    text: str,
    rel_doc: Path,
    deployed_index: dict[str, set[str]],
    errors: list[str],
    *,
    local_skill: str | None = None,
) -> None:
    for target_skill, rel_ref in DEPLOYED_SKILL_REF_RE.findall(text):
        if rel_ref not in deployed_index.get(target_skill, ()):
            errors.append(f"{rel_doc}: broken skill reference ~/.agents/skills/{target_skill}/{rel_ref}")
    if local_skill is not None:
        for ref_name in LOCAL_REF_RE.findall(text):
            errors.append(
                f"{rel_doc}: relative reference references/{ref_name}; "
                f"use ~/.agents/skills/{local_skill}/references/{ref_name}"
            )


def skill_contract_errors(repo_root: Path) -> list[str]:
    """Return layout, frontmatter, and markdown-reference violations for repo-owned skills."""
    skills_dir = repo_root / AGENT_TREE / "exact_skills"
    if not skills_dir.is_dir():
        return []
    templates_root = (repo_root / "home" / ".chezmoitemplates").resolve()
    errors: list[str] = []
    indexed = _index_deployed_files(skills_dir, repo_root, errors)
    deployed_index = indexed[0] if indexed is not None else None
    docs_by_skill = indexed[1] if indexed is not None else None
    sop = repo_root / GLOBAL_SOP
    if deployed_index is not None and sop.is_file():
        _check_skill_links(sop.read_text(encoding="utf-8"), GLOBAL_SOP, deployed_index, errors)
    pending_fm: list[tuple[Path, str, str]] = []
    for skill_dir in sorted(skills_dir.iterdir()):
        if not skill_dir.is_dir():
            continue
        rel_dir = skill_dir.relative_to(repo_root)
        if not skill_dir.name.startswith("exact_k-"):
            errors.append(f"{rel_dir}: skill directory must use exact_k-<name>")
            continue
        expected_name = skill_dir.name.removeprefix("exact_")
        entry = skill_dir / "readonly_SKILL.md"
        writable_entry = skill_dir / "SKILL.md"
        if writable_entry.is_file():
            errors.append(f"{rel_dir}/SKILL.md: must use readonly_SKILL.md, not SKILL.md")
        if not entry.is_file():
            if not writable_entry.is_file():
                errors.append(f"{rel_dir}: missing readonly_SKILL.md")
        else:
            match = FRONTMATTER_RE.match(entry.read_text(encoding="utf-8"))
            if match is None:
                errors.append(f"{rel_dir}/readonly_SKILL.md: missing YAML frontmatter")
            else:
                pending_fm.append((rel_dir / "readonly_SKILL.md", expected_name, match.group(1) or ""))
        if deployed_index is None or docs_by_skill is None:
            continue
        for doc, is_external, deployed in docs_by_skill.get(expected_name, ()):
            if (
                not doc.is_file()
                or (not is_external and doc.name.startswith("symlink_"))
                or not deployed.endswith(".md")
            ):
                continue
            rel_doc = doc.relative_to(repo_root)
            text = doc.read_text(encoding="utf-8")
            _check_skill_links(text, rel_doc, deployed_index, errors, local_skill=expected_name)
            if not is_external and doc.name.endswith(".tmpl"):
                uncommented = GO_TEMPLATE_COMMENT_RE.sub("", text)
                for tmpl_rel in TEMPLATE_INCLUDE_RE.findall(uncommented):
                    target = (templates_root / tmpl_rel).resolve()
                    if not target.is_relative_to(templates_root) or not target.is_file():
                        errors.append(f"{rel_doc}: missing includeTemplate target {tmpl_rel}")
                        continue
                    _check_skill_links(
                        target.read_text(encoding="utf-8"),
                        target.relative_to(repo_root.resolve()),
                        deployed_index,
                        errors,
                        local_skill=expected_name,
                    )
    for (rel_entry, expected_name, _), parsed in zip(
        pending_fm, _parse_frontmatter_batch([raw for _, _, raw in pending_fm])
    ):
        err = parsed.get("error")
        if isinstance(err, str):
            errors.append(f"{rel_entry}: {err}")
            continue
        name = parsed.get("name")
        if name != expected_name:
            errors.append(f"{rel_entry}: frontmatter name {name!r} must match {expected_name!r}")
        if not parsed.get("hasDescription"):
            errors.append(f"{rel_entry}: missing non-empty frontmatter description")
        if parsed.get("badToolVersion"):
            errors.append(f"{rel_entry}: frontmatter tool_version must be '<binary> <version>'")
    return errors


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv
    repo_root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    if not (repo_root / AGENT_TREE).is_dir():
        print(f"verify_agent_file_sizes: missing {AGENT_TREE} under {repo_root}", file=sys.stderr)
        return 1
    offenders = oversized_files(repo_root)
    contract_errors = skill_contract_errors(repo_root)
    for path, size in warning_files(repo_root):
        print(f"verify_agent_file_sizes: warning: {size:>6}  {path} (>= {WARN_BYTES} bytes; split soon)")
    if offenders:
        print(
            f"verify_agent_file_sizes: {len(offenders)} file(s) at/over {MAX_BYTES} bytes "
            "(harness view tools truncate them; split or disclose behind pointers):",
            file=sys.stderr,
        )
        for path, size in offenders:
            print(f"  {size:>6}  {path}", file=sys.stderr)
    if contract_errors:
        print(
            f"verify_agent_file_sizes: {len(contract_errors)} skill contract violation(s):",
            file=sys.stderr,
        )
        for error in contract_errors:
            print(f"  \u2717 {error}", file=sys.stderr)
    if offenders or contract_errors:
        return 1
    print(f"verify_agent_file_sizes: all agent markdown files under {MAX_BYTES} bytes and skill contracts valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
