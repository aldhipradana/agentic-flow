# Project context

Decisions, constraints and open questions that the code and commit history do not show.
Maintained with the record-decision skill; edit by hand when needed.

## Decisions

- **2026-12-19: Codex subagent models are tiered by role: explorer `gpt-6-luna` at medium effort, worker `gpt-6.1-terra` high, reviewer and reasoner `gpt-6.2-sol` high; test-runner stays `gpt-6-luna` low.**
  Why: the explorer is called often, so it stays on the cheapest model, at medium rather than low effort for accuracy; stronger models go to implementation and the on-request review and reasoning, and the reviewer gets high effort because catching subtle bugs is its job. `gpt-6.2-terra` was not offered, so the worker uses `gpt-6.1-terra`, at high rather than medium effort.
  Rejected: `gpt-6-luna` at xhigh or max effort for every role; Astra models.
  Who: aldhipradana.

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
