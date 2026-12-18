# Project context

Decisions, constraints and open questions that the code and commit history do not show.
Maintained with the record-decision skill; edit by hand when needed.

## Decisions

- **2026-12-19: Subagents may nest one level (Claude Code `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=2`, Codex `max_depth = 2`), and only `worker` and `reviewer` may spawn, and only `explorer`.**
  Why: worker and reviewer sometimes need investigation mid-task. The role limit is set only in the policy and role prompts, because Claude Code ignores `Agent(type)` lists in subagent files and a `permissions.deny` rule would also block the main session.
  Rejected: depth 1 (no nesting); letting worker or reviewer spawn workers or any role, since the reviewer could then change files through a nested worker.
  Who: aldhipradana.

- **2026-12-19: The Claude Code explorer and reasoner subagents are read-only through a `tools: Read, Grep, Glob` allowlist, with no shell.**
  Why: with `disallowedTools: Write, Edit, NotebookEdit` they could still write files through Bash.
  Rejected: keeping Bash with a prompt rule against writing, since nothing enforces it.
  Who: aldhipradana. Ref: 8801074

## Constraints

## Open questions
