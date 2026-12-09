import json
import os
import stat
from unittest import mock

from helpers import NAETestCase

from nae_installer import fsops


class Backups(NAETestCase):
    def latest(self):
        bid = self.backups()[-1]
        return bid, json.loads((self.root / "nae-backups" / bid / "backup.json").read_text())

    def test_backup_manifest_contents(self):
        self.make_v11()
        self.run_cli("install", expect=0)
        bid, data = self.latest()
        self.assertEqual(data["operation"], "install")
        self.assertEqual(data["nae_version"], "1.3.0")
        self.assertTrue(data["complete"])
        self.assertIn("created_at", data)
        paths = {e["path"]: e for e in data["entries"]}
        self.assertNotIn("settings.json", paths)
        self.assertNotIn("RTK.md", paths)
        self.assertNotIn("agents/implementer.md", paths)  # unchanged, not touched
        rm = paths["native-engineering/RESOURCE_MANAGEMENT.md"]
        self.assertTrue(rm["existed"])
        for key in ("sha256", "size", "mode", "after_sha256"):
            self.assertIn(key, rm)
        self.assertFalse(paths["native-engineering/RTK_OUTPUT.md"]["existed"])
        stored = (self.root / "nae-backups" / bid / "files" / "native-engineering"
                  / "RESOURCE_MANAGEMENT.md").read_bytes()
        self.assertEqual(fsops.sha256_bytes(stored), rm["sha256"])

    def test_backups_are_private(self):
        if os.name != "posix":
            self.skipTest("POSIX permissions")
        self.run_cli("install", expect=0)
        bid, _ = self.latest()
        for p in (self.root / "nae-backups", self.root / "nae-backups" / bid):
            self.assertEqual(stat.S_IMODE(os.stat(str(p)).st_mode), 0o700)

    def test_rollback_fresh_install(self):
        self.add_user_config()
        before = self.snapshot()
        dirs = self.dirs()
        self.run_cli("install", expect=0)
        self.run_cli("rollback", expect=0)
        self.assertEqual(before, self.snapshot())
        self.assertEqual(dirs, {d for d in self.dirs()
                                if d != "nae-backups" and not d.startswith("nae-backups/")})

    def test_rollback_upgrade_restores_v11(self):
        self.make_v11()
        before = self.snapshot()
        self.run_cli("install", expect=0)
        self.run_cli("rollback", expect=0)
        self.assertEqual(before, self.snapshot())

    def test_rollback_conflict_when_edited_after(self):
        self.make_v11()
        self.run_cli("install", expect=0)
        self.write("native-engineering/RESOURCE_MANAGEMENT.md", b"user edit after upgrade")
        before = self.snapshot()
        self.run_cli("rollback", expect=2)
        self.assertEqual(before, self.snapshot())
        self.run_cli("rollback", "--force", expect=0)

    def test_rollback_list_and_specific_id(self):
        self.run_cli("install", expect=0)
        first = self.backups()[0]
        self.run_cli("install", "--rtk", "on", expect=0)
        self.run_cli("rollback", "--list", expect=0)
        self.assertIn(first, self.last_out)
        self.run_cli("rollback", "--to", first, expect=2)  # later install changed files
        self.run_cli("rollback", expect=0)  # undo the --rtk on step
        self.assertFalse(self.exists("native-engineering/RTK_OUTPUT.md"))

    def test_rollback_rejects_traversal_id(self):
        self.run_cli("install", expect=0)
        self.run_cli("rollback", "--to", "../../etc", expect=2)

    def test_rollback_rejects_tampered_entry_path(self):
        self.run_cli("install", expect=0)
        bid, data = self.latest()
        data["entries"].append({"path": "../outside.txt", "existed": False})
        (self.root / "nae-backups" / bid / "backup.json").write_text(json.dumps(data))
        self.run_cli("rollback", "--to", bid, expect=2)
        self.assertFalse((self.root.parent / "outside.txt").exists())

    def test_rollback_rejects_corrupt_stored_copy(self):
        self.make_v11()
        self.run_cli("install", expect=0)
        bid, _ = self.latest()
        stored = (self.root / "nae-backups" / bid / "files" / "native-engineering"
                  / "RESOURCE_MANAGEMENT.md")
        stored.write_bytes(b"tampered")
        before = self.snapshot()
        self.run_cli("rollback", "--to", bid, expect=3)
        self.assertEqual(before, self.snapshot())

    def test_old_backups_never_deleted(self):
        self.run_cli("install", expect=0)
        self.run_cli("install", "--rtk", "on", expect=0)
        self.run_cli("uninstall", expect=0)
        self.assertEqual(len(self.backups()), 3)


class FailureRecovery(NAETestCase):
    def fail_on_nth_write(self, n):
        real = fsops.atomic_write
        calls = {"n": 0}

        def flaky(path, data, mode=None):
            if "nae-backups" not in str(path):
                calls["n"] += 1
                if calls["n"] == n:
                    raise OSError("simulated disk failure")
            return real(path, data, mode)
        return mock.patch.object(fsops, "atomic_write", side_effect=flaky)

    def test_failed_fresh_install_is_reverted(self):
        self.add_user_config()
        before = self.snapshot()
        dirs = self.dirs()
        with self.fail_on_nth_write(5):
            self.run_cli("install", expect=1)
        self.assertIn("reverted", self.last_err)
        self.assertEqual(before, self.snapshot())
        self.assertEqual(dirs | {"nae-backups"}, {d for d in self.dirs()
                                                  if not d.startswith("nae-backups/")})
        data = json.loads((self.root / "nae-backups" / self.backups()[-1] / "backup.json")
                          .read_text())
        self.assertTrue(data["failed"])
        self.assertFalse(data["complete"])

    def test_failed_upgrade_is_reverted(self):
        self.make_v11()
        before = self.snapshot()
        with self.fail_on_nth_write(2):
            self.run_cli("install", expect=1)
        self.assertEqual(before, self.snapshot())

    def test_failed_backup_writes_nothing(self):
        self.make_v11()
        before = self.snapshot()
        real = fsops.atomic_write

        def fail_backup(path, data, mode=None):
            if "nae-backups" in str(path):
                raise OSError("backup disk full")
            return real(path, data, mode)
        with mock.patch.object(fsops, "atomic_write", side_effect=fail_backup):
            code = self.run_cli("install")
        self.assertNotEqual(code, 0)
        self.assertEqual(before, self.snapshot())
