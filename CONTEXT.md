# Project context

Decisions, constraints and open questions that the code and commit history do not show.
Maintained with the record-decision skill; edit by hand when needed.

## Decisions

- **2026-12-19: The Claude Code explorer and reasoner subagents are read-only through a `tools: Read, Grep, Glob` allowlist, with no shell.**
  Why: with `disallowedTools: Write, Edit, NotebookEdit` they could still write files through Bash.
  Rejected: keeping Bash with a prompt rule against writing, since nothing enforces it.
  Who: aldhipradana. Ref: 8801074

## Constraints

## Open questions
