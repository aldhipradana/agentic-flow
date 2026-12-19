# Project context

Decisions, constraints and open questions that the code and commit history do not show.
Maintained with the record-decision skill; edit by hand when needed.

## Decisions

- **2026-12-20: The Codex root chooses workers by implementation risk and judgment, using `worker-small` (GPT-6 Luna high) for known patterns, `worker` (GPT-6.1 Terra high) by default, and `worker-complex` (GPT-6.2 Sol medium) for subtle correctness risks.**
  Why: save credits on predictable work, keep Terra as the implementation baseline, and reserve Sol for costly mistakes. Choose the higher tier when unsure. Escalate incorrect implementations one tier, resolve environment or briefing issues at the same tier, and reassess after Sol fails.
  Rejected: routing by file count alone or adding a separate quick tier before comparing first-pass success, elapsed time, and credits per completed task.
  Who: aldhipradana.

- **2026-12-19: The Claude Code main agent picks each worker's model and effort per task: Sonnet medium for fully specified changes to one or two files that need no judgment, Sonnet high for small, clearly specified changes that must fit surrounding code, otherwise the role default Opus medium.**
  Why: small, straightforward tasks should run cheap and fast instead of mostly on Opus. The main agent picks the higher tier when unsure and reruns a failed Sonnet task one tier up, because a redo costs more than the saving.
  Rejected: a separate Jev-style decider subagent role, because the main agent already has the task in context and a subagent call costs more than it saves on small tasks.
  Who: aldhipradana.

- **2026-12-19: Other Codex roles keep `explorer` on GPT-6 Luna medium, `test-runner` on Luna low, and the on-request `reviewer` and `reasoner` on GPT-6.2 Sol high.**
  Why: frequent searches need accuracy at low cost, test output filtering is simple, and review needs enough reasoning to catch subtle bugs.
  Rejected: Luna at xhigh or max effort for every role and Astra models for subagents.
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
