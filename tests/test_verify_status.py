import json

from helpers import NAETestCase, SETTINGS


class Verify(NAETestCase):
    def test_verify_not_installed(self):
        self.run_cli("verify", expect=3)

    def test_verify_detects_modification(self):
        self.run_cli("install", expect=0)
        self.write("native-engineering/SUBAGENT_ROUTING.md", b"changed")
        self.run_cli("verify", expect=3)
        self.assertIn("SUBAGENT_ROUTING.md was modified", self.last_out)

    def test_verify_detects_missing_import_target(self):
        self.run_cli("install", "--rtk", "on", expect=0)
        (self.root / "native-engineering" / "RTK_OUTPUT.md").unlink()
        self.run_cli("verify", expect=3)
        self.assertIn("imports missing file native-engineering/RTK_OUTPUT.md", self.last_out)

    def test_verify_detects_removed_block(self):
        self.run_cli("install", expect=0)
        self.write("CLAUDE.md", "nothing here\n")
        self.run_cli("verify", expect=3)

    def test_verify_is_read_only(self):
        self.run_cli("install", expect=0)
        before = self.snapshot(include_backups=True)
        self.run_cli("verify", expect=0)
        self.run_cli("status", expect=0)
        self.assertEqual(before, self.snapshot(include_backups=True))


class Status(NAETestCase):
    def test_status_reports_rtk(self):
        self.add_user_config(rtk=True)
        self.run_cli("status", expect=0)
        self.assertIn("RTK import in CLAUDE.md (@RTK.md): yes", self.last_out)
        self.assertIn("RTK hooks in settings.json: 1", self.last_out)
        self.assertNotIn("WARNING", self.last_out)

    def test_status_warns_on_duplicate_rtk_hooks(self):
        s = json.loads(json.dumps(SETTINGS))
        s["hooks"]["PreToolUse"].append(
            {"matcher": "Bash", "hooks": [{"type": "command", "command": "rtk hook claude"}]})
        self.write("settings.json", json.dumps(s))
        self.run_cli("status", expect=0)
        self.assertIn("RTK hooks in settings.json: 2", self.last_out)
        self.assertIn("WARNING", self.last_out)

    def test_status_tolerates_bad_settings(self):
        self.write("settings.json", "{oops")
        self.run_cli("status", expect=0)
        self.assertIn("unreadable", self.last_out)

    def test_status_without_config_dir(self):
        self.root = self.tmp / "missing"
        self.run_cli("status", expect=0)
        self.assertIn("does not exist", self.last_out)
