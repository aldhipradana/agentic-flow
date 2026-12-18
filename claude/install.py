#!/usr/bin/env python3
"""Install the Claude Code subagent setup from this directory.

Installs three things, for the current user (default) or for one project:

  * the role files in agents/      -> ~/.claude/agents/      or <project>/.claude/agents/
  * the env entries in settings.json -> ~/.claude/settings.json or <project>/.claude/settings.json
  * the subagent-policy section of CLAUDE.md -> ~/.claude/CLAUDE.md or <project>/CLAUDE.md

Nothing you changed locally is overwritten unless you pass --force, and every
file --force replaces is backed up first as <name>.bak. Run with --dry-run to
see what would change. Uses only the Python standard library (3.8+).
"""

import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE_AGENTS = HERE / "agents"
SOURCE_SETTINGS = HERE / "settings.json"
SOURCE_POLICY = HERE / "CLAUDE.md"
START = "<!-- claude-subagent-policy:start -->"
END = "<!-- claude-subagent-policy:end -->"


class SetupError(Exception):
    pass


class Installer:
    def __init__(self, claude_dir, claude_md, force=False, dry_run=False, out=None):
        self.claude_dir = Path(claude_dir)
        self.claude_md = Path(claude_md)
        self.force = force
        self.dry_run = dry_run
        self.out = out or sys.stdout
        self.errors = 0
        self.skipped = 0

    # -- reporting ---------------------------------------------------------

    def report(self, status, path, detail=""):
        line = "  {:<11} {}".format(status, path)
        if detail:
            line += "  ({})".format(detail)
        print(line, file=self.out)

    def skip(self, path, detail):
        self.skipped += 1
        self.report("skipped", path, detail + "; rerun with --force to replace")

    def error(self, path, detail):
        self.errors += 1
        self.report("ERROR", path, detail)

    # -- file helpers ------------------------------------------------------

    def backup(self, path):
        backup = path.with_name(path.name + ".bak")
        if not self.dry_run:
            shutil.copy2(str(path), str(backup))
        return backup

    def write(self, path, text, newline="\n"):
        if self.dry_run:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", dir=str(path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline=newline) as handle:
                handle.write(text)
            os.replace(tmp, str(path))
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    @staticmethod
    def read(path):
        """Return (text with \\n line endings, newline style used on disk)."""
        raw = path.read_bytes().decode("utf-8")
        newline = "\r\n" if "\r\n" in raw else "\n"
        return raw.replace("\r\n", "\n"), newline

    # -- steps -------------------------------------------------------------

    def install_agents(self):
        print("Agents:", file=self.out)
        target_dir = self.claude_dir / "agents"
        sources = sorted(SOURCE_AGENTS.glob("*.md"))
        if not sources:
            self.error(SOURCE_AGENTS, "no role files found")
            return
        for source in sources:
            target = target_dir / source.name
            if not target.exists():
                if not self.dry_run:
                    target_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(str(source), str(target))
                self.report("installed", target)
            elif self.read(target)[0] == self.read(source)[0]:
                self.report("up to date", target)
            elif self.force:
                backup = self.backup(target)
                if not self.dry_run:
                    shutil.copyfile(str(source), str(target))
                self.report("replaced", target, "backup at " + str(backup))
            else:
                self.skip(target, "differs from this repository")

    def install_settings(self):
        print("Settings:", file=self.out)
        target = self.claude_dir / "settings.json"
        wanted = json.loads(SOURCE_SETTINGS.read_text(encoding="utf-8")).get("env", {})
        newline = "\n"
        if target.exists():
            text, newline = self.read(target)
            try:
                settings = json.loads(text) if text.strip() else {}
            except ValueError as exc:
                self.error(target, "not valid JSON, left unchanged: {}".format(exc))
                return
            if not isinstance(settings, dict):
                self.error(target, "top level is not a JSON object, left unchanged")
                return
        else:
            settings = {}

        env = settings.get("env")
        if env is None:
            env = settings["env"] = {}
        elif not isinstance(env, dict):
            self.error(target, '"env" is not a JSON object, left unchanged')
            return

        changed, conflicts = [], []
        for key, value in wanted.items():
            if env.get(key) == value:
                continue
            if key in env and not self.force:
                conflicts.append("{}={}".format(key, env[key]))
                continue
            env[key] = value
            changed.append("{}={}".format(key, value))

        if changed:
            detail = "set " + ", ".join(changed)
            existed = target.exists()
            if existed:
                # Rewriting reformats the whole file, so keep the original.
                detail += "; backup at " + str(self.backup(target))
            self.write(target, json.dumps(settings, indent=2, ensure_ascii=False) + "\n", newline)
            self.report("updated" if existed else "installed", target, detail)
        if conflicts:
            self.skip(target, "kept your values " + ", ".join(conflicts))
        if not changed and not conflicts:
            self.report("up to date", target)

    @staticmethod
    def find_section(text, source_name):
        starts, ends = text.count(START), text.count(END)
        if starts == 0 and ends == 0:
            return None
        if starts != 1 or ends != 1:
            raise SetupError("{} must contain exactly one start and one end marker".format(source_name))
        begin = text.index(START)
        end = text.index(END) + len(END)
        if end <= begin:
            raise SetupError("{} has the end marker before the start marker".format(source_name))
        return begin, end

    def install_policy(self):
        print("Policy:", file=self.out)
        source_text = self.read(SOURCE_POLICY)[0]
        try:
            span = self.find_section(source_text, str(SOURCE_POLICY))
        except SetupError as exc:
            self.error(SOURCE_POLICY, str(exc))
            return
        if span is None:
            self.error(SOURCE_POLICY, "subagent-policy markers not found")
            return
        section = source_text[span[0]:span[1]]
        target = self.claude_md

        if not target.exists():
            self.write(target, section + "\n")
            self.report("installed", target)
            return

        text, newline = self.read(target)
        try:
            existing = self.find_section(text, str(target))
        except SetupError as exc:
            self.error(target, str(exc) + ", left unchanged")
            return

        if existing is None:
            body = text.rstrip("\n")
            self.write(target, (body + "\n\n" if body else "") + section + "\n", newline)
            self.report("updated", target, "appended the subagent policy")
        elif text[existing[0]:existing[1]] == section:
            self.report("up to date", target)
        elif self.force:
            backup = self.backup(target)
            self.write(target, text[:existing[0]] + section + text[existing[1]:], newline)
            self.report("replaced", target, "policy section only; backup at " + str(backup))
        else:
            self.skip(target, "policy section differs from this repository")

    def run(self):
        if self.dry_run:
            print("Dry run: nothing will be written.", file=self.out)
        self.install_agents()
        self.install_settings()
        self.install_policy()
        if self.errors:
            print("\nFinished with {} error(s).".format(self.errors), file=self.out)
            return 1
        if self.skipped:
            print("\nDone; {} item(s) kept as they were.".format(self.skipped), file=self.out)
        else:
            print("\nDone.", file=self.out)
        if not self.dry_run:
            print("Start a new Claude Code session to load the changes.", file=self.out)
        return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Install the Claude Code subagent roles, settings and delegation policy.")
    parser.add_argument("--project", metavar="DIR",
                        help="install into this project (DIR/.claude/ and DIR/CLAUDE.md) instead of ~/.claude/")
    parser.add_argument("--force", action="store_true",
                        help="replace files and values that differ from this repository (backups are kept as .bak)")
    parser.add_argument("--dry-run", action="store_true", help="show what would change without writing anything")
    args = parser.parse_args(argv)

    if args.project:
        project = Path(args.project).expanduser().resolve()
        if not project.is_dir():
            parser.error("project directory not found: {}".format(project))
        claude_dir, claude_md = project / ".claude", project / "CLAUDE.md"
    else:
        claude_dir = Path.home() / ".claude"
        claude_md = claude_dir / "CLAUDE.md"

    print("Installing into {}".format(claude_dir))
    return Installer(claude_dir, claude_md, force=args.force, dry_run=args.dry_run).run()


if __name__ == "__main__":
    sys.exit(main())
