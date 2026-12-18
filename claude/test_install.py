import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parent / "install.py"
spec = importlib.util.spec_from_file_location("install", SCRIPT)
install = importlib.util.module_from_spec(spec)
spec.loader.exec_module(install)

ROLES = sorted(p.name for p in install.SOURCE_AGENTS.glob("*.md"))
WANTED_ENV = json.loads(install.SOURCE_SETTINGS.read_text(encoding="utf-8"))["env"]
SOURCE_POLICY = install.SOURCE_POLICY.read_text(encoding="utf-8")
SECTION = SOURCE_POLICY[SOURCE_POLICY.index(install.START):SOURCE_POLICY.index(install.END) + len(install.END)]


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.claude_dir = self.root / ".claude"
        self.claude_md = self.claude_dir / "CLAUDE.md"
        self.settings = self.claude_dir / "settings.json"

    def tearDown(self):
        self.tmp.cleanup()

    def run_installer(self, **kwargs):
        out = io.StringIO()
        code = install.Installer(self.claude_dir, self.claude_md, out=out, **kwargs).run()
        return code, out.getvalue()

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def snapshot(self):
        return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_fresh_install_creates_everything(self):
        code, out = self.run_installer()
        self.assertEqual(code, 0, out)
        for role in ROLES:
            self.assertEqual((self.claude_dir / "agents" / role).read_bytes(),
                             (install.SOURCE_AGENTS / role).read_bytes())
        self.assertEqual(json.loads(self.settings.read_text(encoding="utf-8")), {"env": WANTED_ENV})
        self.assertEqual(self.claude_md.read_text(encoding="utf-8"), SECTION + "\n")
        self.assertNotIn("claude-decision-log", self.claude_md.read_text(encoding="utf-8"))

    def test_second_run_changes_nothing(self):
        self.run_installer()
        before = self.snapshot()
        code, out = self.run_installer()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.snapshot(), before)
        self.assertNotIn("installed", out)
        self.assertNotIn("updated", out)

    def test_dry_run_writes_nothing(self):
        code, out = self.run_installer(dry_run=True)
        self.assertEqual(code, 0, out)
        self.assertFalse(self.root.joinpath(".claude").exists())
        self.assertIn("installed", out)

    def test_settings_keep_other_keys_and_back_up(self):
        original = json.dumps({"theme": "dark", "env": {"OTHER": "1"}, "permissions": {"allow": ["x"]}})
        self.write(self.settings, original)
        code, out = self.run_installer()
        self.assertEqual(code, 0, out)
        settings = json.loads(self.settings.read_text(encoding="utf-8"))
        self.assertEqual(settings["theme"], "dark")
        self.assertEqual(settings["permissions"], {"allow": ["x"]})
        self.assertEqual(settings["env"], dict({"OTHER": "1"}, **WANTED_ENV))
        self.assertEqual(self.settings.with_name("settings.json.bak").read_text(encoding="utf-8"), original)

    def test_conflicting_env_value_kept_unless_forced(self):
        key = next(iter(WANTED_ENV))
        self.write(self.settings, json.dumps({"env": {key: "99"}}))
        code, out = self.run_installer()
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(self.settings.read_text(encoding="utf-8"))["env"][key], "99")
        self.assertIn("kept your values", out)

        code, out = self.run_installer(force=True)
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(self.settings.read_text(encoding="utf-8"))["env"][key], WANTED_ENV[key])

    def test_invalid_settings_left_unchanged(self):
        self.write(self.settings, "{ not json")
        code, out = self.run_installer()
        self.assertEqual(code, 1)
        self.assertIn("not valid JSON", out)
        self.assertEqual(self.settings.read_text(encoding="utf-8"), "{ not json")

    def test_non_object_env_left_unchanged(self):
        self.write(self.settings, json.dumps({"env": ["A=1"]}))
        code, out = self.run_installer()
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(self.settings.read_text(encoding="utf-8")), {"env": ["A=1"]})

    def test_modified_role_kept_unless_forced(self):
        role = self.claude_dir / "agents" / ROLES[0]
        self.write(role, "my local version\n")
        code, out = self.run_installer()
        self.assertEqual(code, 0, out)
        self.assertEqual(role.read_text(encoding="utf-8"), "my local version\n")
        self.assertIn("skipped", out)

        code, out = self.run_installer(force=True)
        self.assertEqual(code, 0, out)
        self.assertEqual(role.read_bytes(), (install.SOURCE_AGENTS / ROLES[0]).read_bytes())
        self.assertEqual(role.with_name(role.name + ".bak").read_text(encoding="utf-8"), "my local version\n")

    def test_role_with_only_line_ending_differences_is_up_to_date(self):
        source = (install.SOURCE_AGENTS / ROLES[0]).read_text(encoding="utf-8")
        role = self.claude_dir / "agents" / ROLES[0]
        self.write(role, source.replace("\n", "\r\n"))
        code, out = self.run_installer()
        self.assertEqual(code, 0, out)
        self.assertNotIn("skipped", out)

    def test_policy_appended_to_existing_claude_md(self):
        self.write(self.claude_md, "# My rules\n\nBe brief.\n")
        code, out = self.run_installer()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.claude_md.read_text(encoding="utf-8"),
                         "# My rules\n\nBe brief.\n\n" + SECTION + "\n")

    def test_changed_policy_replaced_only_with_force_and_keeps_surroundings(self):
        old = "intro\n\n{}\nold policy\n{}\n\n<!-- claude-decision-log:start -->\nlog\n<!-- claude-decision-log:end -->\n".format(
            install.START, install.END)
        self.write(self.claude_md, old)
        code, out = self.run_installer()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.claude_md.read_text(encoding="utf-8"), old)

        code, out = self.run_installer(force=True)
        self.assertEqual(code, 0, out)
        text = self.claude_md.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("intro\n\n" + SECTION + "\n\n<!-- claude-decision-log:start -->"))
        self.assertNotIn("old policy", text)
        self.assertEqual(self.claude_md.with_name("CLAUDE.md.bak").read_text(encoding="utf-8"), old)

    def test_policy_keeps_crlf_line_endings(self):
        self.write(self.claude_md, "# Rules\r\n")
        self.run_installer()
        raw = self.claude_md.read_bytes().decode("utf-8")
        self.assertIn(install.START, raw)
        self.assertNotIn("\n", raw.replace("\r\n", ""))

    def test_malformed_markers_left_unchanged(self):
        broken = "{}\nno end marker\n".format(install.START)
        self.write(self.claude_md, broken)
        code, out = self.run_installer(force=True)
        self.assertEqual(code, 1)
        self.assertEqual(self.claude_md.read_text(encoding="utf-8"), broken)


class MainTests(unittest.TestCase):
    def test_project_option_targets_project_paths(self):
        with tempfile.TemporaryDirectory() as tmp, patch("sys.stdout", new_callable=io.StringIO):
            code = install.main(["--project", tmp])
            project = Path(tmp)
            self.assertEqual(code, 0)
            self.assertTrue((project / ".claude" / "agents" / ROLES[0]).exists())
            self.assertTrue((project / ".claude" / "settings.json").exists())
            self.assertIn(install.START, (project / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_default_targets_home(self):
        with tempfile.TemporaryDirectory() as tmp, patch("sys.stdout", new_callable=io.StringIO), \
                patch.object(install.Path, "home", return_value=Path(tmp)):
            self.assertEqual(install.main([]), 0)
            self.assertIn(install.START, (Path(tmp) / ".claude" / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_missing_project_directory_is_rejected(self):
        with patch("sys.stderr", new_callable=io.StringIO), self.assertRaises(SystemExit) as raised:
            install.main(["--project", str(Path(tempfile.gettempdir()) / "does-not-exist-agentic-flow")])
        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
