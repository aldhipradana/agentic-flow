#!/usr/bin/env python3
"""Scaffold a Claude Code mod into a project's .claude/skills/<name>/ folder.

Usage: python3 scaffold_mod.py NAME [--shape SHAPE] [--description TEXT]
                               [--root DIR] [--no-validate]

  NAME           kebab-case mod name; also the plugin name and the folder name.
  --shape        starter to copy from templates/: blank (default), pane, band,
                 status, tool-guard or command.
  --description  one line for plugin.json (and the slash command, if any).
  --root         project root; defaults to the enclosing Git repository's top
                 level, else the current directory.
  --no-validate  skip `claude plugin validate` after writing.

Writes .claude-plugin/plugin.json (author: git user.name, never an email),
hooks/hooks.json, hooks/register.ts(x), types/index.d.ts (pane and band) and a
.gitignore for the engine's generated types. Refuses to touch an existing
folder. Prints a JSON summary on stdout. Exits 0 when written (check the
summary's "validate": ok or skipped), 1 when written but validation failed,
2 when nothing was written.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent / "templates"
SHAPES = sorted(p.name for p in TEMPLATES.iterdir() if p.is_dir())
NAME_RE = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
# Folder names Windows reserves for devices; a mod can't be stored under them.
WINDOWS_RESERVED = {"con", "prn", "aux", "nul",
                    *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
DEFAULT_DESCRIPTION = "A Claude Code mod."
# The engine writes its type declarations here once it loads the mod.
GITIGNORE = ".claude-plugin/types/\n"


class ScaffoldError(Exception):
    pass


def write(path, text):
    """Write UTF-8 text with LF line endings on every platform."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_json(path, data):
    write(path, json.dumps(data, indent=2) + "\n")


def check_name(name):
    if not NAME_RE.fullmatch(name) or len(name) > 64 or name in WINDOWS_RESERVED:
        raise ScaffoldError(
            f"invalid mod name {name!r}: use lowercase letters, digits and single hyphens, "
            "starting with a letter (at most 64 characters, not a Windows device name)"
        )
    return name


def git(args, cwd):
    """Return a git command's trimmed stdout, or "" when git or the value is missing."""
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                           encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def project_root(cwd):
    top = git(["rev-parse", "--show-toplevel"], cwd)
    return Path(top).resolve() if top else Path(cwd).resolve()


def render(text, name, description):
    # Names are kebab-case, so they are safe inside quotes and identifiers.
    # Descriptions go in as JSON strings, which are valid TypeScript literals.
    return (
        text.replace("__MOD_DESCRIPTION_JSON__", json.dumps(description))
        .replace("__MOD_NAME__", name)
    )


def build(staging, name, shape, description, author=""):
    """Write the mod into the empty staging folder; return its relative file list."""
    source = TEMPLATES / shape
    for path in sorted(source.rglob("*")):
        if path.is_file():
            write(staging / path.relative_to(source),
                  render(path.read_text(encoding="utf-8"), name, description))

    modules = sorted(p.name for p in (staging / "hooks").glob("register.*"))
    if len(modules) != 1:
        raise ScaffoldError(f"template {shape!r} must hold exactly one hooks/register.* module")

    manifest = {"name": name, "version": "0.1.0", "description": description}
    if author:
        # A name only: an email in a committed manifest would publish it.
        manifest["author"] = {"name": author}
    if (staging / "types" / "index.d.ts").is_file():
        manifest["types"] = "./types/index.d.ts"

    write_json(staging / ".claude-plugin" / "plugin.json", manifest)
    write_json(staging / "hooks" / "hooks.json", {"modules": [f"./{modules[0]}"]})
    write(staging / ".gitignore", GITIGNORE)

    return sorted(p.relative_to(staging).as_posix() for p in staging.rglob("*") if p.is_file())


def scaffold(name, shape="blank", description=DEFAULT_DESCRIPTION, root=None):
    check_name(name)
    if shape not in SHAPES:
        raise ScaffoldError(f"unknown shape {shape!r}; choose one of: {', '.join(SHAPES)}")
    description = " ".join((description or "").split()) or DEFAULT_DESCRIPTION

    root = Path(root).resolve() if root else project_root(Path.cwd())
    if not root.is_dir():
        raise ScaffoldError(f"project root {root} is not a directory")
    target = root / ".claude" / "skills" / name
    if target.exists():
        raise ScaffoldError(f"{target} already exists; edit that mod in place instead")

    target.parent.mkdir(parents=True, exist_ok=True)
    # Stage beside the target, then rename, so a failure leaves no half-written mod.
    staging = Path(tempfile.mkdtemp(prefix=f".{name}-", dir=target.parent))
    try:
        files = build(staging, name, shape, description, git(["config", "user.name"], root))
        rename(staging, target)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return target, files


def rename(source, target, attempts=3):
    """Rename, retrying briefly: on Windows a scanner can hold a new folder open for a moment."""
    for attempt in range(attempts):
        try:
            return source.rename(target)
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.5)


def validate(target):
    """Run `claude plugin validate`; return (status, output) where status is ok/failed/skipped."""
    claude = shutil.which("claude")
    if not claude:
        return "skipped", "`claude` is not on PATH; run `claude plugin validate` yourself."
    try:
        r = subprocess.run([claude, "plugin", "validate", str(target)],
                           capture_output=True, encoding="utf-8", errors="replace", timeout=120)
    except subprocess.TimeoutExpired:
        return "skipped", "`claude plugin validate` timed out after 120 s."
    except OSError as e:
        return "skipped", f"`claude plugin validate` could not run: {e}"
    return ("ok" if r.returncode == 0 else "failed"), (r.stdout + r.stderr).strip()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Scaffold a Claude Code mod into .claude/skills/<name>/.")
    parser.add_argument("name")
    parser.add_argument("--shape", default="blank", choices=SHAPES)
    parser.add_argument("--description", default=DEFAULT_DESCRIPTION)
    parser.add_argument("--root")
    parser.add_argument("--no-validate", action="store_true")
    args = parser.parse_args(argv)

    try:
        target, files = scaffold(args.name, args.shape, args.description, args.root)
    except (ScaffoldError, OSError) as e:
        # Nothing was written either way: scaffold() removes its staging folder.
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    status, output = ("skipped", "--no-validate given.") if args.no_validate else validate(target)
    print(json.dumps({
        "path": str(target),
        "shape": args.shape,
        "files": files,
        "validate": status,
        "validate_output": output,
    }, indent=2))
    return 1 if status == "failed" else 0


if __name__ == "__main__":
    sys.exit(main())
