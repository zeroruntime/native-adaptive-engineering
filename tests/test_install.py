import json

from helpers import NAETestCase, PAYLOAD

from nae_installer.claude_md import block_imports

CORE_IMPORTS = ["native-engineering/ENGINEERING.md", "native-engineering/SUBAGENT_ROUTING.md",
                "native-engineering/RESOURCE_MANAGEMENT.md"]
UNRELATED = ["settings.json", "agents/my-own-agent.md", "skills/demo/SKILL.md", "RTK.md"]


class FreshInstall(NAETestCase):
    def test_fresh_install_without_rtk(self):
        self.run_cli("install", expect=0)
        self.assertEqual(block_imports(self.read("CLAUDE.md").decode()), CORE_IMPORTS)
        self.assertFalse(self.exists("native-engineering/RTK_OUTPUT.md"))
        for p in (PAYLOAD / "agents").glob("*.md"):
            self.assertEqual(self.read("agents/" + p.name), p.read_bytes())
        man = json.loads(self.read("native-engineering/.nae-manifest.json"))
        self.assertEqual(man["nae_version"], "1.3.0")
        self.assertFalse(man["rtk"])
        self.assertTrue(man["claude_md_created"])
        self.run_cli("verify", expect=0)

    def test_core_has_no_rtk_reference_without_integration(self):
        self.run_cli("install", "--rtk", "off", expect=0)
        for imp in block_imports(self.read("CLAUDE.md").decode()):
            self.assertTrue(self.exists(imp), imp)
        self.assertNotIn(b"RTK_OUTPUT", self.read("CLAUDE.md"))

    def test_rtk_auto_detected_from_existing_import(self):
        self.add_user_config(rtk=True)
        self.run_cli("install", expect=0)
        imports = block_imports(self.read("CLAUDE.md").decode())
        self.assertEqual(imports, CORE_IMPORTS + ["native-engineering/RTK_OUTPUT.md"])
        self.assertIn("\n@RTK.md\n", self.read("CLAUDE.md").decode())

    def test_rtk_forced_on_and_off(self):
        self.run_cli("install", "--rtk", "on", expect=0)
        self.assertTrue(self.exists("native-engineering/RTK_OUTPUT.md"))
        self.run_cli("install", "--rtk", "off", expect=0)
        self.assertFalse(self.exists("native-engineering/RTK_OUTPUT.md"))
        self.assertNotIn(b"RTK_OUTPUT", self.read("CLAUDE.md"))
        self.run_cli("verify", expect=0)

    def test_rtk_choice_persists_on_auto_upgrade(self):
        self.run_cli("install", "--rtk", "on", expect=0)
        self.run_cli("install", expect=0)
        self.assertTrue(self.exists("native-engineering/RTK_OUTPUT.md"))

    def test_unrelated_config_preserved(self):
        self.add_user_config()
        before = self.snapshot()
        self.run_cli("install", expect=0)
        self.assertUnchanged(before, UNRELATED)
        text = self.read("CLAUDE.md").decode()
        self.assertTrue(text.startswith(before["CLAUDE.md"].decode()))

    def test_repeat_install_is_noop(self):
        self.add_user_config()
        self.run_cli("install", expect=0)
        before = self.snapshot(include_backups=True)
        self.run_cli("install", expect=0)
        self.assertIn("Nothing to do", self.last_out)
        self.assertEqual(before, self.snapshot(include_backups=True))

    def test_dry_run_writes_nothing(self):
        self.add_user_config()
        before = self.snapshot(include_backups=True)
        dirs = self.dirs()
        self.run_cli("install", "--dry-run", expect=0)
        self.assertIn("dry run", self.last_out)
        self.assertEqual(before, self.snapshot(include_backups=True))
        self.assertEqual(dirs, self.dirs())

    def test_crlf_claude_md_preserved(self):
        self.write("CLAUDE.md", b"# Mine\r\n\r\nRule one.\r\n")
        self.run_cli("install", expect=0)
        data = self.read("CLAUDE.md")
        self.assertTrue(data.startswith(b"# Mine\r\n\r\nRule one.\r\n"))
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))

    def test_missing_config_dir_is_created(self):
        self.root = self.tmp / "fresh" / ".claude"
        self.run_cli("install", expect=0)
        self.assertTrue(self.exists("native-engineering/ENGINEERING.md"))

    def test_upgrade_alias(self):
        self.run_cli("upgrade", expect=0)
        self.run_cli("verify", expect=0)

    def test_file_permissions_preserved_on_replace(self):
        import os
        import stat
        if os.name != "posix":
            self.skipTest("POSIX permissions")
        self.add_user_config()
        os.chmod(str(self.root / "CLAUDE.md"), 0o600)
        self.run_cli("install", expect=0)
        self.assertEqual(stat.S_IMODE(os.stat(str(self.root / "CLAUDE.md")).st_mode), 0o600)
