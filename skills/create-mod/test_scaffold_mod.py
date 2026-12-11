import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import scaffold_mod


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class ScaffoldTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        # Keep tests independent of the machine's git identity.
        author = patch.object(scaffold_mod, "git", return_value="")
        author.start()
        self.addCleanup(author.stop)

    def make(self, name="demo", shape="blank", description="A demo mod."):
        return scaffold_mod.scaffold(name, shape, description, self.root)

    def test_every_shape_writes_a_loadable_layout(self):
        for shape in scaffold_mod.SHAPES:
            with self.subTest(shape=shape):
                target, files = self.make(f"demo-{shape}", shape)
                self.assertEqual(target, self.root / ".claude" / "skills" / f"demo-{shape}")
                self.assertIn(".claude-plugin/plugin.json", files)
                self.assertIn(".gitignore", files)

                modules = read_json(target / "hooks" / "hooks.json")["modules"]
                self.assertEqual(len(modules), 1)
                self.assertTrue((target / "hooks" / modules[0]).is_file())

                manifest = read_json(target / ".claude-plugin" / "plugin.json")
                self.assertEqual(manifest["name"], f"demo-{shape}")
                self.assertEqual(manifest["version"], "0.1.0")
                has_types = (target / "types" / "index.d.ts").is_file()
                self.assertEqual(manifest.get("types") == "./types/index.d.ts", has_types)

                for path in target.rglob("*"):
                    if path.is_file():
                        data = path.read_bytes()
                        self.assertNotIn(b"__MOD_", data, path)
                        self.assertNotIn(b"\r\n", data, path)

    def test_state_shapes_declare_their_state_under_the_mod_name(self):
        for shape in ("pane", "band"):
            with self.subTest(shape=shape):
                target, _ = self.make(f"my-{shape}", shape)
                contract = (target / "types" / "index.d.ts").read_text(encoding="utf-8")
                module = next((target / "hooks").glob("register.*")).read_text(encoding="utf-8")
                self.assertIn(f"'my-{shape}':", contract)
                self.assertIn(f"plugin: 'my-{shape}'", module)

    def test_description_is_a_safe_typescript_string(self):
        target, _ = self.make("cmd", "command", 'Say "hi"\\ and\n  more')
        module = (target / "hooks" / "register.ts").read_text(encoding="utf-8")
        self.assertIn('description: "Say \\"hi\\"\\\\ and more"', module)
        self.assertEqual(read_json(target / ".claude-plugin" / "plugin.json")["description"],
                         'Say "hi"\\ and more')

    def test_blank_description_falls_back_to_the_default(self):
        target, _ = self.make(description="   \n ")
        self.assertEqual(read_json(target / ".claude-plugin" / "plugin.json")["description"],
                         scaffold_mod.DEFAULT_DESCRIPTION)

    def test_author_is_a_name_and_never_an_email(self):
        with patch.object(scaffold_mod, "git", return_value="Ada Lovelace"):
            target, _ = self.make()
        manifest = read_json(target / ".claude-plugin" / "plugin.json")
        self.assertEqual(manifest["author"], {"name": "Ada Lovelace"})

        target, _ = self.make("no-author")
        self.assertNotIn("author", read_json(target / ".claude-plugin" / "plugin.json"))

    def test_refuses_an_existing_folder_and_leaves_it_untouched(self):
        existing = self.root / ".claude" / "skills" / "demo"
        existing.mkdir(parents=True)
        (existing / "keep.txt").write_text("mine", encoding="utf-8")
        with self.assertRaisesRegex(scaffold_mod.ScaffoldError, "already exists"):
            self.make()
        self.assertEqual([p.name for p in existing.iterdir()], ["keep.txt"])

    def test_rejects_bad_names_and_shapes(self):
        for name in ("Demo", "demo_mod", "-demo", "demo-", "de--mo", "1demo", "a" * 65, "../x",
                     "demo\n", "aux", "nul", "com1", "lpt9"):
            with self.subTest(name=name), self.assertRaises(scaffold_mod.ScaffoldError):
                self.make(name)
        with self.assertRaisesRegex(scaffold_mod.ScaffoldError, "unknown shape"):
            self.make(shape="nope")

    def test_failure_leaves_no_partial_mod(self):
        with patch.object(scaffold_mod, "build", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.make()
        self.assertEqual(list((self.root / ".claude" / "skills").iterdir()), [])

    def test_cli_reports_json_and_exit_codes(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = scaffold_mod.main(["cli-mod", "--shape", "status",
                                      "--root", str(self.root), "--no-validate"])
        self.assertEqual(code, 0)
        report = json.loads(out.getvalue())
        self.assertEqual(report["validate"], "skipped")
        self.assertIn("hooks/register.ts", report["files"])

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = scaffold_mod.main(["cli-mod", "--root", str(self.root), "--no-validate"])
        self.assertEqual(code, 2)
        self.assertIn("already exists", err.getvalue())

        with patch.object(scaffold_mod, "validate", return_value=("failed", "bad")), \
                contextlib.redirect_stdout(io.StringIO()):
            code = scaffold_mod.main(["bad-mod", "--root", str(self.root)])
        self.assertEqual(code, 1)

    def test_filesystem_error_exits_2_with_nothing_written(self):
        err = io.StringIO()
        with patch.object(scaffold_mod, "rename", side_effect=PermissionError("in use")), \
                contextlib.redirect_stderr(err):
            code = scaffold_mod.main(["locked", "--root", str(self.root), "--no-validate"])
        self.assertEqual(code, 2)
        self.assertIn("in use", err.getvalue())
        self.assertEqual(list((self.root / ".claude" / "skills").iterdir()), [])

    def test_validate_that_cannot_run_is_skipped(self):
        target, _ = self.make()
        with patch.object(scaffold_mod.shutil, "which", return_value="claude"), \
                patch.object(scaffold_mod.subprocess, "run", side_effect=PermissionError("denied")):
            status, output = scaffold_mod.validate(target)
        self.assertEqual(status, "skipped")
        self.assertIn("denied", output)

    def test_rename_retries_a_briefly_locked_folder(self):
        source = self.root / "src"
        source.mkdir()
        real = Path.rename
        calls = []

        def flaky(path, target):
            calls.append(target)
            if len(calls) == 1:
                raise PermissionError("busy")
            return real(path, target)

        with patch.object(Path, "rename", flaky), patch.object(scaffold_mod.time, "sleep"):
            scaffold_mod.rename(source, self.root / "dst")
        self.assertEqual(len(calls), 2)
        self.assertTrue((self.root / "dst").is_dir())


if __name__ == "__main__":
    unittest.main()
