"""Review finding history and CommonMark-aware report/prompt checks for `,task`."""

from __future__ import annotations

import re
import time

STEP = (
    "a step ~/AGENTS.md §1 makes part of the task (named by the request, or reversible and changing nothing outside "
    "this machine the request did not name, when it is in the request's scope (fixes from a review the request ran on "
    "the user's own work count) or fixes a defect in the change's impact (§3 step 1); or a §3 step 7 cleanup k-cleanup "
    "allows; never a §5 action §5 does not allow, a live check §3 step 4 keeps for the user's ask, or a step the user "
    "asked you to ask about first)"
)
PROPOSED = "an item outside the request's scope that fixes no defect in the change's impact (§3 steps 1 and 8) under `Proposed:`"
UNVERIFIED = (
    "a claim only a live check could settle under `Open:` as §3 step 8 says, after reading and naming the sources "
    "that bear on it"
)
FINAL = (
    "Your reply replaces your last answer: write the whole current answer with the fixes folded in (~/AGENTS.md §8)."
)

MISSING_CHECKED_MSG = (
    "Files changed this turn, and the final message has no `Checked:` list. Run any check §3 steps 3-4 call for that "
    "the change still needs, then list one item per Done-when item or changed behavior under `Checked:` with its "
    "command and result, or a `file:line`; put "
    "a claim only a live check could settle under `Open:` as ~/AGENTS.md §3 step 8 says, after reading and naming the sources that bear on it."
)
QUESTION_MSG = (
    f"The final message ends with a question outside `Decision needed:`. If its answer is {STEP}, do it now. "
    "Keep a question only for what needs the user's judgment (§1), last, under `Decision needed:`, with your pick. "
    f"Put {PROPOSED}, {UNVERIFIED}, and one you cannot do now under `Open:` with its blocker."
)

CHECKED_RE = re.compile(r"^[\s>*_#+-]*Checked(?:\*\*|__)?(?:[ \t]*\([^)\n]*\))?(?::|[ \t]*$)", re.MULTILINE)
ASK_ME_RE = re.compile(r"\bask(?:ing)? (?:me|us)\b", re.IGNORECASE)
NEGATED_RE = re.compile(
    r"(?:(?:n['’]t|\b(?:do|does|did|wo|ca|need|should|could|would|must)nt|\bnot|\bnever|\bno need|\bwithout)"
    r"(?:\s+(?!hesitate\b)\w+){0,3}|\b(?:stop|quit|avoid)(?:\s+(?!(?:and|then|to|but|or|just|instead)\b)\w+){0,2})\s*\Z",
    re.IGNORECASE,
)
CONDITION_RE = re.compile(r"^\s*(?:if|unless|when|whenever)\b", re.IGNORECASE)
DECISION_RE = re.compile(r"^[\s>*_#-]*Decision needed(\*\*)?:")
DECISION_SOLO_RE = re.compile(r"^[\s>*_#-]*Decision needed[*_]*:[*_\s]*\Z")
LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s", re.MULTILINE)
LIST_LINE_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")
REPORT_LIST_RE = re.compile(r"^[\s>*_#-]*(?:\*\*)?(?:Open|Proposed)(\*\*)?:")
LIST_ONLY_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s.*(?:\n(?:\s*(?:[-*+]|\d+[.)])\s|[ \t]+\S).*)*\s*\Z")
DEFERRED_RE = re.compile(
    r"^[ \t]*(?:#{1,6}[ \t]+)?(?:\*\*|__)?(?:(?:Known gaps|Not done|Not yet done|(?:Still|Left) to do|"
    r"Remaining (?:work|steps|items)|(?:Suggested |Recommended |Possible )?(?:Next steps?|Follow[- ]?ups?)|"
    r"TODOs?|Unverified|Not verified|Deferred)(?:[ \t]*\([^)\n]*\))?(?:\*\*|__)?(?::(?:\*\*|__)?|[ \t]*$)|"
    r"(?:Next|Remaining|Pending)(?:\*\*|__)?:(?:\*\*|__)?[ \t]*$)"
    r"(?![*_ \t—–-]*(?:\n\s*(?:(?:[-*+]|\d+[.)])[ \t]+)?)?[*_]*(?:none|n/a|nothing)[*_.]*[ \t]*$(?!\n[ \t]*\S))",
    re.IGNORECASE | re.MULTILINE,
)
LIST_WANTED_RE = re.compile(
    r"(?:^|[.?!;:]\s*|\b(?:please|and|then|also|just|can you|could you)\s+)(?:list|show(?: me)?|give me|tell me)\b"
    r"[^.?!\n]{0,30}\b(?:next steps?|gaps|remaining|left|to-?dos?|follow[- ]?ups?)\b|"
    r"\bwhat(?:['’]s| is| are)\s+(?:next|left|remaining|missing)\b|\bwhat remains\b|\bhand[- ]?off\b|"
    r"(?:[\"'“‘`]\s*(?:\*\*)?(?:known gaps|not done|not yet done|(?:still|left) to do|"
    r"remaining(?: work| steps| items)?|next(?: steps?)?|follow[- ]?ups?|to-?dos?|unverified|not verified|"
    r"pending|deferred)\b|\b(?:known gaps|next steps?|follow[- ]?ups?|to-?dos?|unverified|not verified|deferred)"
    r"[:\"'”’`*]*\s+(?:list|section|heading|block)\b)",
    re.IGNORECASE,
)


def get(card: dict, group: str, identity: str) -> dict:
    found = next((r for r in card.get(group, []) if r["id"] == identity.upper()), None)
    if found is None:
        raise ValueError(f"unknown {identity}")
    return found


def append(card: dict, group: str, prefix: str, **fields) -> dict:
    entries = card.setdefault(group, [])
    entry = {"id": f"{prefix}{len(entries) + 1}", "created": time.time(), **fields}
    entries.append(entry)
    return entry


def resolve_finding(card: dict, identity: str, note: str, status: str) -> dict:
    if not isinstance(note, str) or not note.strip():
        raise ValueError(f"{status} needs non-empty evidence or reason")
    finding = get(card, "findings", identity)
    finding.pop("claim", None)
    finding.update(status=status, note=note.strip(), resolved=time.time())
    return finding


def remember_findings(card: dict, candidates: list[dict]) -> list[dict]:
    kept = []
    for candidate in candidates[:5]:
        anchor, concern = candidate.get("anchor"), candidate.get("concern")
        if not isinstance(anchor, str) or not anchor.strip() or not isinstance(concern, str) or not concern.strip():
            raise ValueError("each finding needs an anchor and concern")
        previous = next(
            (f for f in reversed(card.get("findings", [])) if f["anchor"] == anchor and f["concern"] == concern),
            None,
        )
        quote = candidate.get("quote")
        reopen = isinstance(quote, str) and bool(quote.strip())
        if previous and previous["status"] != "open" and not reopen:
            continue
        if previous and previous["status"] == "open":
            kept.append(previous)
        else:
            extra = {"quote": quote.strip()} if reopen else {}
            kept.append(append(card, "findings", "F", anchor=anchor, concern=concern, status="open", **extra))
    return list({finding["id"]: finding for finding in kept}.values())


_LIST = re.compile(r"^( {0,3}(?:[-+*]|\d{1,9}[.)]))( +|\Z)")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)\Z")
_HTML_BLOCK = re.compile(
    r"^ {0,3}</?(?:address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|"
    r"dialog|dir|div|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|h[1-6]|head|header|hr|html|"
    r"iframe|legend|li|link|main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|search|section|summary|"
    r"table|tbody|td|tfoot|th|thead|title|tr|track|ul)(?:[ \t]|/?>|\Z)",
    re.I,
)


def _is_blank(text: str) -> bool:
    return text.strip(" ") == ""


def _html_end(text: str, paragraph: bool):
    for opening, closing in ((r"<!--", r"-->"), (r"<\?", r"\?>"), (r"<!\[CDATA\[", r"\]\]>"), (r"<![A-Z]", r">")):
        if re.match(r"^ {0,3}" + opening, text):
            return re.compile(closing)
    raw = re.match(r"^ {0,3}<(pre|script|style|textarea)(?:[ \t>]|\Z)", text, re.I)
    if raw:
        return re.compile(r"</" + raw[1] + r">", re.I)
    if _HTML_BLOCK.match(text):
        return re.compile(r"^ *\Z")
    if not paragraph and re.match(
        r"^ {0,3}(?:</[A-Za-z][A-Za-z0-9-]*[ \t]*>|<[A-Za-z][A-Za-z0-9-]*"
        r"(?:[ \t]+[A-Za-z_:][\w.:-]*(?:[ \t]*=[ \t]*(?:[^\"'=<>` \t]+|'[^']*'|\"[^\"]*\"))?)*[ \t]*/?>)[ \t]*\Z",
        text,
    ):
        return re.compile(r"^ *\Z")
    return None


def _opens_fence(marker) -> bool:
    return marker is not None and (marker[1][0] != "`" or "`" not in marker[2])


def _thematic_break(text: str) -> bool:
    return re.match(r"^ {0,3}(?:(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})\Z", text) is not None


def _interrupts_paragraph(text: str) -> bool:
    return (
        _is_blank(text)
        or _opens_fence(_FENCE.match(text))
        or _thematic_break(text)
        or _html_end(text, True) is not None
        or re.match(r"^ {0,3}(?:#{1,6}(?:[ \t]|\Z)|>|(?:[-+*]|0{0,8}1[.)])[ \t]+[^ \t])", text) is not None
    )


def _continue_containers(text: str, containers: list[tuple[int | None, bool]]):
    # None denotes a quote; a list stores its content indent and whether it is empty.
    matched = 0
    for index, (indent, empty) in enumerate(containers):
        if indent is None:
            quote = re.match(r"^ {0,3}> ?", text)
            if not quote:
                break
            text = text[quote.end() :]
        elif _is_blank(text):
            if empty:
                break
        else:
            if len(text) - len(text.lstrip(" ")) < indent:
                break
            text = text[indent:]
            containers[index] = (indent, False)
        matched += 1
    return text, matched


def _open_containers(text: str, containers: list[tuple[int | None, bool]]):
    while True:
        quote = re.match(r"^ {0,3}> ?", text)
        if quote:
            containers.append((None, False))
            text = text[quote.end() :]
            continue
        item = _LIST.match(text)
        if not item or _thematic_break(text):
            return text
        empty = item.end() == len(text)
        indent = len(item[1]) + (1 if len(item[2]) > 4 or empty else len(item[2]))
        containers.append((indent, empty))
        text = text[indent:]


def _report_prose(answer: str):
    """Yield lines outside quoted, fenced, and HTML blocks under CommonMark container rules."""
    containers: list[tuple[int | None, bool]] = []
    fence, html, paragraph = None, None, False
    for raw in answer.splitlines():
        line = raw.rstrip("\r")
        text, matched = _continue_containers(line.expandtabs(4), containers)
        lazy = matched < len(containers) and paragraph and not _LIST.match(text) and not _interrupts_paragraph(text)
        if not lazy and matched < len(containers):
            del containers[matched:]
            fence, html, paragraph = None, None, False
        depth = len(containers)
        if not (fence or html or lazy or (paragraph and not _interrupts_paragraph(text))):
            text = _open_containers(text, containers)
        if len(containers) != depth:
            paragraph = False
        marker = _FENCE.match(text)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip(" \t"):
                fence = None
            continue
        if not html and not lazy and _opens_fence(marker):
            fence, paragraph = marker[1], False
            continue
        if not html and not lazy:
            html = _html_end(text, paragraph)
        is_html = html is not None
        if html and html.search(text):
            html = None
        setext = not lazy and paragraph and re.match(r"^ {0,3}(?:=+|-+)[ \t]*\Z", text)
        paragraph = (
            not is_html
            and not _is_blank(text)
            and not setext
            and not _interrupts_paragraph(text)
            and (paragraph or not text.startswith("    "))
        )
        if not any(indent is None for indent, _ in containers):
            yield line


def prose(message: str) -> str:
    lines = [
        re.sub(
            r"^[ \t]*[-*+][ \t]+(?=(?:\*\*|__)?(?:Decision needed|Open|Proposed)(?::|\*\*:|__:))",
            "",
            line,
        )
        for line in _report_prose(message)
    ]
    return "\n".join(lines).strip()


def asks_to_ask(prompt: str) -> bool:
    for match in ASK_ME_RE.finditer(prompt):
        before = prompt[: match.start()]
        tail = re.split(r"[.!?;,\n]", before)[-1]
        if not (NEGATED_RE.search(before) and not CONDITION_RE.search(tail)):
            return True
    return False


def list_wanted(prompt: str) -> bool:
    return bool(LIST_WANTED_RE.search(prompt))


def ends_with_question(prose_text: str) -> bool:
    lines = prose_text.split("\n")
    return bool(re.search(r"\?[*_)\"'\s]*\Z", lines[-1] if lines else ""))


def list_header(prose_text: str) -> str | None:
    lines = prose_text.split("\n")
    j = len(lines) - 1
    if j < 0 or not LIST_LINE_RE.match(lines[j]):
        return None
    while j >= 0 and (LIST_LINE_RE.match(lines[j]) or re.match(r"^[ \t]+\S", lines[j]) or not lines[j].strip()):
        j -= 1
    return lines[j] if j >= 0 else None


def marks_decision(prose_text: str) -> bool:
    paragraphs = re.split(r"\n\s*\n", prose_text)
    list_dropped = False
    while len(paragraphs) > 1 and LIST_ONLY_RE.match(paragraphs[-1]):
        paragraphs.pop()
        list_dropped = True
    last = paragraphs[-1] if paragraphs else ""
    if len(paragraphs) >= 2 and DECISION_SOLO_RE.match(paragraphs[-2]):
        return True
    return bool(DECISION_RE.match(last)) and (
        not list_dropped or bool(re.search(r":[*_\s]*\Z", last)) or bool(LIST_ITEM_RE.search(last))
    )


def asks_user(message: str) -> bool:
    cleaned = re.sub(r"`[^`\n]*`|\bhttps?://\S+", "", prose(message))
    return "?" in cleaned or any(DECISION_RE.match(line) for line in cleaned.split("\n"))


def deferral_message(heading: str) -> str:
    return (
        f"The final message lists work under `{heading}`, which the ~/AGENTS.md §3 step 8 report has no slot for. "
        f"Do each item that is {STEP} now. "
        f"Put an item that needs the user's judgment (§1) under `Decision needed:` with your pick, {PROPOSED}, "
        f"{UNVERIFIED}, and an item you cannot do now under `Open:` with its blocker. Steps for the user to run "
        "belong in the answer itself, under no such heading; cleanup you can do is never one of them (§3 step 7)."
    )


def deterministic_findings(
    answer: str,
    prompt: str = "",
    *,
    is_active: bool = False,
    is_changed: bool = False,
    is_ask_wanted: bool | None = None,
    is_list_wanted: bool | None = None,
) -> tuple[list[str], dict[str, bool]]:
    prose_text = prose(answer)
    ask_ok = asks_to_ask(prompt) if is_ask_wanted is None else is_ask_wanted
    list_ok = list_wanted(prompt) if is_list_wanted is None else is_list_wanted

    messages: list[str] = []
    checks: dict[str, bool] = {}

    is_unreported = not bool(CHECKED_RE.search(prose_text)) and is_changed
    checks["unreported"] = is_unreported
    if is_unreported:
        messages.append(MISSING_CHECKED_MSG)

    if is_active and not list_ok:
        deferred = DEFERRED_RE.search(prose_text)
        checks["deferred"] = deferred is not None
        if deferred:
            messages.append(deferral_message(deferred.group(0).strip()))

    if is_active and not ask_ok:
        header = list_header(prose_text) or ""
        is_open_item = bool(REPORT_LIST_RE.match(header))
        checks["question"] = not marks_decision(prose_text) and not is_open_item and ends_with_question(prose_text)
        if checks["question"]:
            messages.append(QUESTION_MSG)

    return messages, checks


def report_items(answer: str):
    """Extract report sections and items outside quoted or fenced Markdown examples."""
    section, item, reported, gap = None, "", False, False
    for line in _report_prose(answer):
        stripped = line.strip()
        if not stripped:
            gap = True
            continue
        match = re.match(
            r"^[\s*_#+-]*(Checked|Assumptions|Proposed|Decision needed|Open)(?:\*\*|__)?"
            r"(?:[ \t]*\([^)\n]*\))?(?::(?:\*\*|__)?\s*(.*)|[ \t]*)$",
            stripped,
        )
        # Prose after a blank line ends a finished item: it is the answer's next paragraph, not more of that item.
        if gap and section and item.strip() and not match and not line[:1].isspace() and not _LIST.match(line):
            yield section, item
            section, item, reported = None, "", True
        gap = False
        bullet = re.match(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)$", line)
        if match or bullet or stripped.startswith("#"):
            if section and (item.strip() or ((match or stripped.startswith("#")) and not reported)):
                yield section, item
                reported = True
            item = ""
            if match:
                section, item = match[1], match[2] or ""
                reported = False
            elif stripped.startswith("#"):
                section = None
            elif bullet:
                item = bullet[1]
        elif section and stripped:
            item += " " + stripped
    if section and (item.strip() or not reported):
        yield section, item
