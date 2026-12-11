---
type: llm
focus: trace
weight: 1
---

The hooks module has a tool.call hook on the Bash tool that returns a deny for git push with --force or -f, including when the flag comes after the remote or branch
