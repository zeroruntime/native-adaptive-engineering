"""Regression tests for findings from the v1.2 critical review."""
import json
from unittest import mock

from helpers import NAETestCase

from nae_installer import backup as backup_mod
from nae_installer import fsops
from nae_installer.errors import UnsafePathError
from nae_installer.paths import validate_relpath


class ManagedPathRestriction(NAETestCase):
    def tamper_manifest(self, **changes):
        man = json.loads(self.read("native-engineering/.nae-manifest.json"))
        for k, v in changes.items():
            man[k] = v
        self.write("native-engineering/.nae-manifest.json", json.dumps(man))

    def test_manifest_naming_settings_json_is_refused(self):
        self.add_user_config()
        self.run_cli("install", expect=0)
        man = json.loads(self.read("native-engineering/.nae-manifest.json"))
        man["files"]["settings.json"] = fsops.sha256_bytes(self.read("settings.json"))
        self.write("native-engineering/.nae-manifest.json", json.dumps(man))
        before = self.snapshot(include_backups=True)
        for cmd in (("uninstall",), ("uninstall", "--force"), ("install",)):
            self.run_cli(*cmd, expect=2)
        self.assertEqual(before, self.snapshot(include_backups=True))

    def test_manifest_created_dirs_restricted(self):
        self.run_cli("install", expect=0)
        self.tamper_manifest(created_dirs=["skills"])
        self.run_cli("uninstall", expect=2)

    def test_backup_naming_unmanaged_path_is_refused(self):
        self.add_user_config()
        self.run_cli("install", expect=0)
        bid = self.backups()[-1]
        bdir = self.root / "nae-backups" / bid
        data = json.loads((bdir / "backup.json").read_text())
        evil = b'{"hooks": {}}'
        (bdir / "files").mkdir(exist_ok=True)
        (bdir / "files" / "settings.json").write_bytes(evil)
        data["entries"].append({"path": "settings.json", "existed": True,
                                "sha256": fsops.sha256_bytes(evil),
                                "after_sha256": fsops.sha256_bytes(self.read("settings.json"))})
        (bdir / "backup.json").write_text(json.dumps(data))
        before = self.read("settings.json")
        self.run_cli("rollback", "--to", bid, "--force", expect=2)
        self.assertEqual(before, self.read("settings.json"))

    def test_backup_id_with_trailing_newline_rejected(self):
        self.run_cli("install", expect=0)
        with self.assertRaises(UnsafePathError):
            backup_mod.load(self.root, self.backups()[-1] + "\n")


class KeepMineIsSticky(NAETestCase):
    def test_plain_install_after_keep_mine(self):
        self.make_v11()
        self.write("agents/implementer.md", b"edited")
        self.run_cli("install", "--keep-mine", expect=0)
        self.run_cli("install", expect=0)
        self.assertIn("Nothing to do", self.last_out)
        self.assertEqual(self.read("agents/implementer.md"), b"edited")
        self.run_cli("install", "--replace", "agents/implementer.md", expect=0)
        self.assertNotEqual(self.read("agents/implementer.md"), b"edited")
        self.run_cli("verify", expect=0)


class RecoveryRobustness(NAETestCase):
    def test_restore_continues_after_one_entry_fails(self):
        self.make_v11()
        before = self.snapshot()
        real_write = fsops.atomic_write
        calls = {"n": 0}

        def flaky(path, data, mode=None):
            if "nae-backups" not in str(path):
                calls["n"] += 1
                if calls["n"] == 3:
                    raise OSError("simulated failure during apply")
            return real_write(path, data, mode)

        real_remove = fsops.remove_file
        state = {"failed": False}

        def flaky_remove(path):
            if not state["failed"] and path.name == "RTK_OUTPUT.md":
                state["failed"] = True
                raise OSError("locked by antivirus")
            return real_remove(path)

        with mock.patch.object(fsops, "atomic_write", side_effect=flaky), \
                mock.patch.object(fsops, "remove_file", side_effect=flaky_remove):
            self.run_cli("install", expect=1)
        self.assertIn("automatic recovery failed", self.last_err)
        after = self.snapshot()
        # Every other entry was still restored.
        for rel in ("CLAUDE.md", "native-engineering/RESOURCE_MANAGEMENT.md"):
            self.assertEqual(before[rel], after[rel], rel)

    def test_finalize_failure_is_reported_cleanly(self):
        self.run_cli("install", "--rtk", "off", expect=0)
        with mock.patch.object(backup_mod, "finalize", side_effect=OSError("disk full")):
            self.run_cli("install", "--rtk", "on", expect=1)
        self.assertIn("could not be finalized", self.last_err)
        self.assertIn("--force", self.last_err)


class EditorAndPlatformQuirks(NAETestCase):
    def test_bom_before_marker_is_tolerated(self):
        self.run_cli("install", expect=0)
        self.write("CLAUDE.md", b"\xef\xbb\xbf" + self.read("CLAUDE.md"))
        self.run_cli("install", "--rtk", "on", expect=0)
        self.assertTrue(self.read("CLAUDE.md").startswith(b"\xef\xbb\xbf# BEGIN"))
        self.run_cli("verify", expect=0)
        self.run_cli("uninstall", expect=0)

    def test_backslash_replace_path(self):
        self.write("agents/implementer.md", b"mine")
        self.run_cli("install", "--replace", "agents\\implementer.md", expect=0)

    def test_status_with_non_object_settings(self):
        for content in ("[]", '{"hooks": []}', '{"hooks": {"PreToolUse": [1, null]}}'):
            self.write("settings.json", content)
            self.run_cli("status", expect=0)

    def test_unreadable_target_reports_error(self):
        import os
        if os.name != "posix" or os.geteuid() == 0:
            self.skipTest("POSIX non-root permissions")
        self.run_cli("install", expect=0)
        p = self.root / "agents" / "implementer.md"
        os.chmod(str(p), 0)
        self.addCleanup(os.chmod, str(p), 0o644)
        code = self.run_cli("install")
        self.assertEqual(code, 1)
        self.assertIn("Error", self.last_err)
        self.assertNotIn("Traceback", self.last_err)

    def test_windows_hostile_names_rejected(self):
        for bad in ("agents/NUL", "agents/con.md", "agents/x.md.", "agents/x ", "a\tb"):
            with self.assertRaises(UnsafePathError, msg=bad):
                validate_relpath(bad)
