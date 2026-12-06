# Code comments

Default to no comment or docstring.
Keep one only when required by law/tooling or when removing it would lose a critical non-obvious constraint that clearer names, types, or code cannot express.
Complexity, a new function, or a request for explanation never makes a comment mandatory; fix confusing code first.

- Remove comments narrating imports, assignments, loops, or steps, plus empty section labels, decorative separators, emoji banners, end markers, and signature-echo docstrings (unless tooling/convention consumes them).
- NEVER use comments, docstrings, or TODOs as implementation plans, progress logs, intermediate solutions, or excuses for unfinished code (keep task state in the task record).
- A necessary workaround comment states the verified external constraint and removal condition once, without narrating fix history.
- In touched code, delete obsolete/redundant comments rather than polishing them;
  verify claims against code and consumers (comments are not proof).
- Preserve license notices, required attribution, compiler/type/lint/formatter directives, generated-file markers, executable doctests, and other machine-consumed text (including docstrings used by runtime introspection or doc generators).
- On a comment-only cleanup, change no executable code, identifiers, imports, layout, or unrelated whitespace.
- Never strip comments with a blanket regex or length limit; verify required text and critical constraints survive in the final diff (accurate nonessential info may be removed).
