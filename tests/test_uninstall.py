from helpers import NAETestCase


class Uninstall(NAETestCase):
    def non_backup_dirs(self):
        return {d for d in self.dirs() if d != "nae-backups" and not d.startswith("nae-backups/")}

    def test_install_then_uninstall_restores_original(self):
        self.add_user_config()
        before, dirs = self.snapshot(), self.dirs()
        self.run_cli("install", expect=0)
        self.run_cli("uninstall", expect=0)
        self.assertEqual(before, self.snapshot())
        self.assertEqual(dirs, self.non_backup_dirs())

    def test_claude_md_created_by_nae_is_removed(self):
        self.run_cli("install", expect=0)
        self.run_cli("uninstall", expect=0)
        self.assertEqual(self.snapshot(), {})

    def test_modified_file_kept_and_reported(self):
        self.run_cli("install", expect=0)
        self.write("agents/implementer.md", b"my edits")
        self.run_cli("uninstall", expect=0)
        self.assertIn("Keeping modified agents/implementer.md", self.last_out)
        self.assertEqual(self.read("agents/implementer.md"), b"my edits")
        self.assertFalse(self.exists("agents/code-reviewer.md"))

    def test_force_removes_modified_file_with_backup(self):
        self.run_cli("install", expect=0)
        self.write("agents/implementer.md", b"my edits")
        self.run_cli("uninstall", "--force", expect=0)
        self.assertFalse(self.exists("agents/implementer.md"))
        self.run_cli("rollback", expect=0)
        self.assertEqual(self.read("agents/implementer.md"), b"my edits")

    def test_edited_block_is_conflict_without_force(self):
        self.add_user_config(rtk=False)
        self.run_cli("install", expect=0)
        text = self.read("CLAUDE.md").decode().replace(
            "# END native-engineering", "@extra.md\n# END native-engineering")
        self.write("CLAUDE.md", text)
        before = self.snapshot(include_backups=True)
        self.run_cli("uninstall", expect=2)  # would leave dangling imports
        self.assertEqual(before, self.snapshot(include_backups=True))
        self.run_cli("uninstall", "--force", expect=0)
        self.assertNotIn("native-engineering", self.read("CLAUDE.md").decode())
        self.assertFalse(self.exists("native-engineering/ENGINEERING.md"))

    def test_uninstall_when_not_installed(self):
        self.add_user_config()
        before = self.snapshot(include_backups=True)
        self.run_cli("uninstall", expect=0)
        self.assertIn("not installed", self.last_out)
        self.assertEqual(before, self.snapshot(include_backups=True))

    def test_uninstall_v11_without_manifest(self):
        self.make_v11(rtk=True)
        self.run_cli("uninstall", expect=0)
        self.assertFalse(self.exists("native-engineering"))
        self.assertFalse(self.exists("agents/implementer.md"))
        self.assertEqual(self.read("CLAUDE.md").decode().strip(), "@RTK.md")
        self.assertTrue(self.exists("RTK.md"))
        self.assertTrue(self.exists("settings.json"))

    def test_uninstall_dry_run(self):
        self.run_cli("install", expect=0)
        before = self.snapshot(include_backups=True)
        self.run_cli("uninstall", "--dry-run", expect=0)
        self.assertEqual(before, self.snapshot(include_backups=True))

    def test_uninstall_script_entrypoint(self):
        import subprocess
        import sys
        from helpers import REPO
        self.run_cli("install", expect=0)
        r = subprocess.run([sys.executable, str(REPO / "uninstall.py"), "--config-dir",
                            str(self.root)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.exists("native-engineering/ENGINEERING.md"))
