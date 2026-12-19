# Agentic Flow

Reusable skills for Codex and Claude Code, plus matching subagent setups for both.

| Skill | Purpose |
| --- | --- |
| [check-issue](skills/check-issue/SKILL.md) | Analyze GitHub or Gitea issues using their text, comments, available images, and repository code. Analysis is the default; implementation requires a request to fix the issue. |
| [create-issue](skills/create-issue/SKILL.md) | Turn requests and findings into grounded GitHub or Gitea issue drafts, then create, comment on, or update issues after the required user approval. |
| [daily-standup](skills/daily-standup/SKILL.md) | Produce a copyable Yesterday/Today standup from verified personal work across local Git repositories, GitHub, and Gitea. |
| [record-decision](skills/record-decision/SKILL.md) | Record decisions, constraints and open questions the user makes or confirms in the project's shared `CONTEXT.md`, and load that file in every later session. See [Decision log](#decision-log). |
| [create-mod](skills/create-mod/SKILL.md) | Claude Code only. Create or update a Claude Code mod in the current project's `.claude/skills/<name>/` from a tested starter (pane, band, status line, tool guard, slash command or blank), build what the user described, and validate it. |

## Install

### Codex

Ask Codex:

```text
Use $skill-installer to install skills/check-issue, skills/create-issue,
skills/daily-standup, and skills/record-decision
from aldhipradana/agentic-flow on the master branch.
```

Restart Codex after installation. The skill installer checks for existing destinations instead of overwriting your customizations.

### Claude Code or manual installation

Clone the repository, then copy the complete skill directories into your personal skills directory:

```sh
git clone https://github.com/aldhipradana/agentic-flow.git
cd agentic-flow
mkdir -p "$HOME/.claude/skills"
for skill in check-issue create-issue daily-standup record-decision create-mod; do
  if [ -e "$HOME/.claude/skills/$skill" ]; then
    echo "Already installed: $skill; review local changes before replacing it."
  else
    cp -R "skills/$skill" "$HOME/.claude/skills/$skill"
  fi
done
```

For manual Codex installation, use `${CODEX_HOME:-$HOME/.codex}/skills` as the destination. Project installations can use `.claude/skills` or the project's supported Codex skills directory. Keep `check-issue/fetch_issue.py` beside its `SKILL.md`.

`create-issue` requires `check-issue` beside it: install both complete skill directories under the same skills directory. Keep `create-issue/post_issues.py` beside its `SKILL.md`.
If you previously installed `check-issue`, update its helper from this repository before using `create-issue`; the earlier version did not provide `forge()`. Review local customizations before replacing an existing skill.

`create-mod` is for Claude Code only, because mods are Claude Code plugins; Codex has nothing to load them. Keep `create-mod/scaffold_mod.py` and `create-mod/templates/` beside its `SKILL.md`. Mods it creates go in the project's `.claude/skills/<name>/`, where Claude Code loads them once the workspace is trusted (run `/reload-plugins` or start a new session).

Claude Code's [skill documentation](https://code.claude.com/docs/en/skills) explains personal and project installation locations.

## Requirements

- A local repository checkout and an assistant with shell access. Image inspection needs an available image tool or user-provided attachments.
- Git and Python 3 for `check-issue`. The helper uses only Python's standard library.
- Python 3.9+ for `create-issue`, with the sibling `check-issue` helper that provides `forge()`. Its posting helper also uses only the standard library.
- Python 3.8+ for `create-mod`; its scaffold helper uses only the standard library. It relies on Claude Code's built-in `plugin-authoring` skill to build the mod, and on the `claude` CLI to validate it (without the CLI the helper still writes the starter and reports validation as skipped). Type-checking a mod needs TypeScript 5.4 or newer.
- An installed and authenticated `gh` CLI for GitHub, or `tea` with a matching saved login for Gitea. The installed `tea` must support `login list` and `api`; check its `--help`. Local Git evidence remains usable for standups when a forge CLI is unavailable.

The helper downloads same-host Gitea attachments through `tea`. GitHub and external-host images are explicitly marked `NOT FETCHED`; the assistant must inspect them using another authorized tool or disclose that they remain unread. Custom GitHub Enterprise hosts need an available authenticated read-only alternative.

No credentials or personal account defaults are bundled. `daily-standup` discovers the current user's identity and timezone; you can specify both in your request.

## Codex subagent setup

The [codex](codex) directory contains eight role configurations, a portable [config fragment](codex/config.toml), and the [delegation policy](codex/AGENTS.md). The primary agent picks a role for each delegated task. Each role file sets its model and reasoning effort.

| Role | Work | Model | Reasoning |
| --- | --- | --- | --- |
| [default](codex/agents/default.toml) | General-purpose fallback | `gpt-6-luna` | `xhigh` |
| [explorer](codex/agents/explorer.toml) | Read-only repository investigation | `gpt-6-luna` | `medium` |
| [worker-small](codex/agents/worker-small.toml) | Low-risk changes following a known pattern | `gpt-6-luna` | `high` |
| [worker](codex/agents/worker.toml) | Standard bounded implementation, including UI work | `gpt-6.1-terra` | `high` |
| [worker-complex](codex/agents/worker-complex.toml) | Agreed changes with subtle correctness risks | `gpt-6.2-sol` | `medium` |
| [reviewer](codex/agents/reviewer.toml) | Independent technical review (on request only) | `gpt-6.2-sol` | `high` |
| [reasoner](codex/agents/reasoner.toml) | Difficult behavior and architecture decisions (on request only) | `gpt-6.2-sol` | `high` |
| [test-runner](codex/agents/test-runner.toml) | Full or noisy test, build and lint runs; returns only failures | `gpt-6-luna` | `low` |

### How Codex chooses a worker

The primary agent handles trivial edits locally. For delegated implementation, it weighs the risk of a mistake and the judgment required. Repeating a known edit across ten files can fit `worker-small`. A validation flow that needs to fit existing code goes to `worker`, the default. Even a one-line change to a transaction boundary can merit `worker-complex`. When unsure between tiers, the primary agent picks the higher one.

Workers start with fresh context (`fork_turns="none"` where supported). The primary agent passes the agreed design, evidence, constraints, scope, and acceptance checks. If an implementation is wrong or misses an edge case, the primary agent inspects the work and sends the current diff and failure evidence to the next tier. After a `worker-complex` failure it reassesses the approach. Missing dependencies and unclear instructions are resolved before retrying the same tier.

To evaluate the tiers, compare first-pass success, elapsed time, and total credits per completed task, including retries, on similar work.

The primary agent owns decisions, integration, final validation, and the final response. It delegates when useful and uses `reasoner` or `reviewer` only when the user explicitly requests that role. The config allows two levels of agents (`max_depth = 2`): the policy and role prompts let only `worker` and `reviewer` spawn a second level, and only `explorer`. Nothing in this config restricts which role a subagent spawns, so that rule lives only in the prompts. The config caps concurrently open subagent threads at five, excluding the primary.

### Install the subagents

From this repository's root, copy the role files into your Codex home. These commands skip existing role files:

```sh
agentic_codex_dir="${CODEX_HOME:-$HOME/.codex}"
mkdir -p "$agentic_codex_dir/agents"
for role in default explorer worker-small worker worker-complex reasoner reviewer test-runner; do
  if [ -e "$agentic_codex_dir/agents/$role.toml" ]; then
    echo "Already configured: $role; review local changes before replacing it."
  else
    cp "codex/agents/$role.toml" "$agentic_codex_dir/agents/$role.toml"
  fi
done
```

Merge [codex/config.toml](codex/config.toml) into your existing `$CODEX_HOME/config.toml` (normally `~/.codex/config.toml`). Update existing `[features]`, `[agents]`, and role tables rather than appending duplicate tables. The `./agents/` paths resolve relative to that config file, so they work after copying the roles into the same Codex home. Keep your existing main-agent model, authentication, providers, plugins, and project settings.

Merge the section between the `codex-subagent-policy` markers in [codex/AGENTS.md](codex/AGENTS.md) into your personal `$CODEX_HOME/AGENTS.md`, or into a project's `AGENTS.md` when the policy should apply only there. Preserve other instructions and replace an existing section with the same markers rather than duplicating it. Restart Codex after changing the setup.

Use a Codex release that supports these custom-agent settings. If your account does not offer one of these models or the configured effort, select supported values in the config fragment and affected role files. Role files set their own model and effort, so changing only the `[agents]` defaults does not change those roles.

Subagents inherit the parent's sandbox and approval settings. A role's `sandbox_mode` field cannot override them. Read-only behavior and the `test-runner` restriction on editing project files depend on instructions. Choose parent permissions that allow any required edits, test caches, and build output.

The [official OpenAI subagent documentation](https://learn.chatgpt.com/docs/agent-configuration/subagents) explains custom roles and runtime overrides. The [configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference) documents role config paths and thread limits. These TOML files are for Codex; the skills above can also be used in Claude Code.

### Use the subagents

```text
Use an explorer to locate the export flow, then a worker to implement the agreed fix.
Use a reasoner to compare these architecture options.
Use a reviewer to check this branch for regressions and missing tests.
Use a test-runner to run the full test suite and report the failures.
```

Use only the roles needed for the task. The delegation policy keeps simple work with the primary agent.

## Claude Code subagent setup

The [claude](claude) directory mirrors the Codex setup with Claude Code's own subagent format: five role files, a [settings fragment](claude/settings.json), and the same [delegation policy](claude/CLAUDE.md) adapted for Claude Code. Models are tiered by role so that frequent, mechanical work runs on cheaper models and the strongest model is reserved for the work that needs it:

| Role | Work | Model | Effort | Tool limits |
| --- | --- | --- | --- | --- |
| [explorer](claude/agents/explorer.md) | Focused repository investigation | `haiku` | Model default | Only `Read`, `Grep`, `Glob` |
| [worker](claude/agents/worker.md) | Bounded implementation and validation | `opus` by default; `sonnet` for small tasks | `medium`; `high` on Sonnet when the change must fit surrounding code | Inherits the parent's tools |
| [reviewer](claude/agents/reviewer.md) | Independent technical review (on request only) | `opus` | `high` | No `Write`, `Edit`, `NotebookEdit`; keeps `Bash` for diffs and tests |
| [reasoner](claude/agents/reasoner.md) | Difficult behavior and architecture decisions (on request only) | `opus` | `high` | Only `Read`, `Grep`, `Glob` |
| [test-runner](claude/agents/test-runner.md) | Full or noisy test, build and lint runs; returns only failures | `haiku` | Model default | Only `Bash`, `Read`, `Grep`, `Glob` |

Explorers run most often and mostly search and read, so they get the cheapest model. Workers get supplied findings and an agreed plan, so Opus at medium effort keeps code quality high without spending deep reasoning on settled decisions. Many worker tasks are smaller than that, so the policy has the main agent pick a tier for each one and pass it on the Agent call: Sonnet at medium for fully specified changes to one or two files that need no judgment, Sonnet at high for small changes that must fit the surrounding code, and the role's Opus default for everything else. It picks the higher tier when unsure and reruns a failed Sonnet task one tier up. The main agent makes this choice itself rather than through a separate classifier role, because it already has the task in context and a subagent call would cost more than it saves on small tasks. The reviewer and reasoner run only on request, so they get Opus at high effort. `test-runner` only runs a command and copies out the failures, so it gets the cheapest model; its value is keeping thousands of lines of test output out of the main session's context. Raise a role's `effort` only when its results fall short.

There is no `default` role: Claude Code's built-in `general-purpose` agent fills that slot. The settings fragment allows one nested level (`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=2`, matching Codex `max_depth = 2`): subagents of the main session can spawn their own, and those cannot spawn further. It also caps concurrent subagents at five (`CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS=5`); nested subagents most likely count toward that cap, so a worker that fans out explorers uses up slots.

Only `worker` and `reviewer` are meant to nest, and only to spawn `explorer`. Claude Code cannot enforce that per role: an `Agent(explorer)` entry in a subagent's `tools` is ignored, and a `permissions.deny` rule for a role would also block the main session from using it. The rule is therefore in the policy and the two role prompts. `explorer`, `reasoner` and `test-runner` have no `Agent` tool, so they cannot spawn at all; the built-in `general-purpose` agent can, and only the policy stops it.

Differences from Codex to keep in mind:

- Claude Code has no per-agent read-only sandbox, so read-only is enforced through each role's tool list. `explorer` and `reasoner` get only `Read`, `Grep` and `Glob`: with no shell they cannot write, and they tell the main agent which command to run when they need git history or test output. `reviewer` keeps `Bash` so it can read diffs and run tests; its prompt forbids writing through Bash, but nothing enforces that. Add `Bash` to its `disallowedTools` if you need a hard guarantee. `test-runner` needs `Bash` to run commands, so the same applies to it: its prompt forbids changing files, dependencies or configuration, but nothing enforces that.
- Each role sets its own `model` and `effort`, so set the values you want in the role files. The `effort` levels available depend on the model; `explorer` leaves effort unset so Haiku uses its default.
- Subagents run with the parent session's permission mode and checks.

### Install the subagents

From this repository's root, run the installer (Python 3.8+, standard library only; on Windows use `python` or `py`):

```sh
python3 claude/install.py --dry-run   # show what would change
python3 claude/install.py             # install for your user, in ~/.claude/
```

It installs three things:

- The role files into `~/.claude/agents/`.
- The `env` entries from [claude/settings.json](claude/settings.json) into `~/.claude/settings.json`, keeping your other settings. A `settings.json.bak` copy is saved whenever the file is rewritten.
- The section between the `claude-subagent-policy` markers in [claude/CLAUDE.md](claude/CLAUDE.md) into `~/.claude/CLAUDE.md`. It is appended when the file has no such section and the rest of the file is left as it is. The decision-log section is not installed; see [Decision log](#decision-log).

Running it again is safe: anything already matching is reported as up to date. A role file, env value or policy section you changed locally is kept and reported as skipped. Pass `--force` to replace those with this repository's versions; each file it replaces is first saved beside it as `<name>.bak`. The installer stops with an error, changing nothing in that file, when `settings.json` is not valid JSON or `CLAUDE.md` has unmatched policy markers.

To use the setup in one project only, pass `--project <dir>`. It writes to `<dir>/.claude/agents/`, `<dir>/.claude/settings.json` and `<dir>/CLAUDE.md`. A project agent overrides a personal agent with the same name.

The installer copies files, so later changes in this repository reach your setup only when you run it again. Start a new session after installing.

Claude Code's [subagent documentation](https://code.claude.com/docs/en/sub-agents) lists every frontmatter field and the nesting and concurrency variables.

### Use the subagents

```text
Use the explorer to locate the export flow, then a worker to implement the agreed fix.
Use the reasoner to compare these architecture options.
Use the reviewer to check this branch for regressions and missing tests.
Use the test-runner to run the full test suite and report the failures.
```

## Decision log

Decisions made in one session are easy to lose by the next, and assistant memory is per-user, so a teammate's decisions never reach your sessions. The decision log keeps them in a `CONTEXT.md` at each project's root, committed with the code:

- **Decisions:** what was chosen, why, what was rejected, who decided, and a commit, PR or issue reference.
- **Constraints:** rules that come from outside the code, such as contracts, regulations or infrastructure limits.
- **Open questions:** items raised but not yet decided.

The main agent writes an entry when the user makes or confirms a decision, while it still has the full context, using the `record-decision` skill. Nothing summarizes whole sessions after the fact, so routine work adds nothing to the file. The first time, the skill also adds `@CONTEXT.md` to the project's `CLAUDE.md`, or a read instruction to its `AGENTS.md`, so every later session loads the file.

### Set it up

1. Install the `record-decision` skill as shown under [Install](#install).
2. Merge the decision-log section from [claude/CLAUDE.md](claude/CLAUDE.md) (between the `claude-decision-log` markers) into `~/.claude/CLAUDE.md`, and from [codex/AGENTS.md](codex/AGENTS.md) (between the `codex-decision-log` markers) into `$CODEX_HOME/AGENTS.md`. It is independent of the subagent policy, so you can install either section alone. Replace an existing section with the same markers rather than duplicating it.
3. Start a new session.

Each project gets its `CONTEXT.md` the first time a decision is recorded there. Commit it, together with the line the skill added to `CLAUDE.md` or `AGENTS.md`, so teammates get both on their next pull.

The whole file is loaded into every session, so keep it short and correct: review `CONTEXT.md` changes like code, and run `/record-decision prune` when it grows past about 150 lines or stops matching the code.

## Use

In Codex:

```text
$check-issue https://github.com/owner/repo/issues/123
$create-issue Draft an issue for the export findings in this conversation
$daily-standup — use Asia/Makassar; today I plan to finish the export flow
```

In Claude Code, invoke `/check-issue`, `/create-issue`, or `/daily-standup` with the same arguments. Ordinary requests such as “check this issue”, “draft an issue for this”, or “generate my daily standup” can also select the skills.

`record-decision` records a decision, constraint or open question in the project's `CONTEXT.md`. With the decision-log policy installed, the assistant also uses it on its own when you make or confirm a decision:

```text
/record-decision we keep exports as background jobs; streaming breaks on mobile
/record-decision constraint: customer data stays in the EU region
/record-decision prune
```

In Codex, use `$record-decision` with the same arguments.

Issue analysis and standup generation leave repository files and forge records untouched. To implement an issue fix, request it explicitly; publishing, commenting, and other external actions need their own authorization.

`create-issue` shows drafts before posting new issues unless you explicitly request “create now” or “post directly”. Comments and updates to existing issues require explicit approval. A dry run checks drafts and references without posting; keep its `.posted.json` progress file when retrying a partially completed batch.

In Claude Code, `/create-mod` creates or updates a mod in the current project:

```text
/create-mod a pane listing my open pull requests from gh, with a refresh button
/create-mod block git push --force for everyone working in this repo
/create-mod update turn-stats so the status line also counts failed tool calls
```

Mods run for everyone who opens and trusts the project, so review them like any other committed code. `create-mod` writes only inside the mod's folder; committing and publishing stay with you.

## Development

Run the helpers' regression tests from the repository root:

```sh
python3 -m unittest discover -s tests -v
python3 -m unittest discover -s skills/create-issue -p 'test_*.py' -v
python3 -m unittest discover -s skills/create-mod -p 'test_*.py' -v
python3 -m unittest discover -s claude -p 'test_*.py' -v
```

Tests cover remote/reference parsing, GitHub comment pagination, API errors, attachment host boundaries, and the saved evidence/digest.
The posting tests use an in-memory forge and cover retry identity, duplicate prevention, body corrections, cross-repository links, and dry-run rejection of changed targets.
`create-mod`'s tests cover every starter shape's layout, placeholder filling, safe description quoting, name checks, refusal to overwrite, and exit codes and cleanup after a failed write. Its `evals/` folder holds test prompts for `claude plugin eval`.
The subagent installer's tests cover a fresh install, idempotent reruns, dry runs, keeping other settings and local changes, `--force` with backups, invalid settings, unmatched policy markers, line endings, and `--project`.
