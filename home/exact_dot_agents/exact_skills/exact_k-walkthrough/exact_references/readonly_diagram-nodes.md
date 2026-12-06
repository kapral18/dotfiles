# Diagram nodes

Fields per clickable node in `walkthrough_diagram(code, summary, nodes)`:

- `title`: display name in details panel
- `description`: component explanation (Markdown)
- `links`: `[{label, url}]` for related files/docs
- `codeSnippet` (optional): excerpt to display
- `threadID` (optional): subthread ID exploring the node

Example ASCII layout:

```text
          +--------------+
          | Auth Service |
          +------+-------+
       +---------+---------+
       v                   v
+-------------+   +-------------------+
| Login Route |   | Verify Middleware |
+-------------+   +-------------------+
```
