---
name: create-mod
description: Create or update a Claude Code mod that lives in the current project's .claude/skills/<name>/ folder, so it is committed with the repo and loads for anyone who opens it. Use whenever the user asks to create, make, add, start, scaffold or "init" a mod (or a plugin with hooks) in or for this project or repo, including a pane, panel, sidebar, band above the prompt, status line entry, toast, slash command, or a hook that blocks, rewrites or reacts to tool calls, and when they ask to change, extend or fix a mod already in the project, even if they never say "mod".
---

# Create mod

A mod is code the Claude Code engine runs: a hooks module that changes Claude Code's own interface or behaviour. It is not a set of instructions like a skill. This skill puts a working mod in `<project>/.claude/skills/<name>/`, where Claude Code loads it for everyone who opens and trusts the project. A bundled script writes a tested starter; you then build what the user described on top of it. Re-running on an existing mod updates it in place.

Requires Python 3.8+, the `claude` CLI (for validation), and Claude Code's built-in `plugin-authoring` skill for the mod API in step 4.

## 1. Find the project and the mod

- **Project root:** `git rev-parse --show-toplevel`, otherwise the current directory. If the workspace holds several repositories and the request doesn't say which, ask.
- **Name:** use the user's name, otherwise derive a short kebab-case one (two or three words) from what the mod does: `issue-pane`, `env-guard`. The name is also the plugin name and, for command-based shapes, the slash command, so keep it something a person would type.
- **Create or update:** if `<root>/.claude/skills/<name>/.claude-plugin/plugin.json` exists, this is an update: skip to step 4. If that folder exists without a plugin manifest, it is something else (likely a skill); pick another name or ask.

## 2. Pick a starter shape

Choose the shape closest to the main thing the user asked for; it gives the mod a working base and the patterns the rest of the code will need.

| Shape | Starter behaviour | Pick it for |
| --- | --- | --- |
| `pane` | Pane listing recent tool calls, reopened by `/<name>`; keeps state | a pane, panel, sidebar, live view, dashboard beside the chat |
| `band` | Row above the prompt with the last turn's time and tool count, Hide button; keeps state | a band, banner or row above the prompt, a reminder that stays visible |
| `status` | Status line entry with the session's tool-call count | a status line, small always-on indicator |
| `tool-guard` | Denies `Edit`/`Write` on `.env` files | blocking, guarding, rewriting or auditing tool calls, "don't let Claude ..." |
| `command` | `/<name>` slash command that answers with text | a slash command, a shortcut that reports something |
| `blank` | Toast when the session starts | anything else (themes, sounds, timers, prompt changes), or no behaviour described |

A pane already includes a slash command, so "a pane I can open with a command" is `pane`, not `command`.

## 3. Scaffold

Run the bundled script by its absolute path (it sits beside this `SKILL.md`); use `python` where `python3` is not on PATH:

```bash
python3 <skill-directory>/scaffold_mod.py <name> --shape <shape> --description "<one line>" --root <project-root>
```

It prints a JSON report (`path`, `files`, `validate`, `validate_output`). Exit 0 means written; its `validate` is `ok`, or `skipped` when `claude` could not run, so step 5 still applies. Exit 1 means written but validation failed (fix it in step 5). Exit 2 means nothing was written, and stderr says why (bad name, unknown shape, folder exists, a filesystem error).

## 4. Build what was asked

If the user only asked for a mod by name with no behaviour, the starter is the result: go to step 5.

Otherwise, load the `plugin-authoring` skill with the Skill tool. It has the mod API, examples and the path of this build's type declarations. If it is not available, stop after the starter and tell the user the mod was scaffolded but not built, rather than guessing at the API. Its "WHERE TO WRITE IT" section points at a session mods folder; for this task ignore that and edit the files in the project's mod folder, because the user wants the mod in the repository, where teammates get it. Then:

- Rewrite `hooks/register.ts(x)` to do what was asked, removing starter behaviour the user did not ask for (the pane's tool-call list, the guard's `.env` rule). Keep the plugin `name`; a different name means a different mod.
- Keep `$.state` values declared in `types/index.d.ts` under the mod's name, and `"types": "./types/index.d.ts"` in `plugin.json`. A mod that stops using state can drop both. If the module switches between `.ts` and `.tsx`, update `hooks/hooks.json`.
- Use `.tsx` for anything that draws with JSX.

**Updating an existing mod:** read every file in its folder first, change only what the request needs, and bump the patch version in `plugin.json` (`0.1.0` → `0.1.1`) so the change is visible. When the fields of a stored value change, change its atom's `shape` tag too: values an earlier version stored outlive a reload, and the tag makes the new code decline them instead of misreading them.

## 5. Check it

Fix whatever these report and run them again until they are clean:

1. `claude plugin validate <mod-folder>`: must pass.
2. Type-check. Once the engine has loaded the mod, `<mod-folder>/.claude-plugin/types/` exists and `tsc -p <mod-folder>` works. Before that, write a temporary `tsconfig.json` outside the project (in a scratch directory) with the compiler options from the header of `plugin-authoring`'s type declarations file, `"files"` naming that file, and `"include"` naming the mod's `hooks` and `types` folders. The declarations need TypeScript 5.4 or newer: check `tsc -v`, and if it is older or missing, say the type-check was skipped and why rather than installing anything unasked.
3. If the mod has `*.test.ts` or `*.test.tsx` files, `claude plugin test <mod-folder>`.

## 6. Report

Tell the user, briefly:

- The mod's folder as a link, its shape, and what it now does.
- The check results, including any warnings or a skipped type-check.
- How to load it: Claude Code loads `.claude/skills/*` mods only in a trusted workspace; in a session already open there, run `/reload-plugins`, otherwise start a new session in the project.
- That once committed, the mod runs for everyone who opens the project, so it is worth reviewing like any other code.

## Boundaries

- Write only inside the mod's folder, plus temporary files in a scratch directory. Leave committing, pushing, publishing, installing packages and editing settings to an explicit request.
- Put no email address, token or other secret in the mod's files: they are meant to be committed.
- A mod can block tools, run processes and read files in every session of the project; call out anything that sends data off the machine.
