import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from helpers import NAETestCase, REPO, symlinks_supported

from nae_installer.errors import UnsafePathError
from nae_installer.paths import is_link_like, resolve_config_dir, validate_relpath


class RelPaths(unittest.TestCase):
    def test_rejects_unsafe(self):
        for bad in ("", "/abs", "../x", "a/../b", "a//b", "./a", "a\\b", "C:/x", "C:x",
                    "a/./b", "a\x00b", "a/", None, 3):
            with self.assertRaises(UnsafePathError, msg=repr(bad)):
                validate_relpath(bad)

    def test_accepts_simple(self):
        for ok in ("CLAUDE.md", "agents/x.md", "native-engineering/.nae-manifest.json",
                   "dir with space/ünïcode.md"):
            validate_relpath(ok)


class ConfigDir(unittest.TestCase):
    def test_precedence(self):
        p, src = resolve_config_dir("/tmp/x", {"CLAUDE_CONFIG_DIR": "/tmp/y"})
        self.assertEqual(src, "--config-dir")
        self.assertEqual(p, Path(os.path.abspath("/tmp/x")))
        p, src = resolve_config_dir(None, {"CLAUDE_CONFIG_DIR": "/tmp/y"})
        self.assertEqual((p, src), (Path(os.path.abspath("/tmp/y")), "CLAUDE_CONFIG_DIR"))

    def test_default_uses_home(self):
        with mock.patch.object(Path, "home", return_value=Path(os.path.abspath("/h"))):
            p, src = resolve_config_dir(None, {})
        self.assertEqual(src, "default")
        self.assertEqual(p, Path(os.path.abspath("/h")) / ".claude")

    def test_tilde_expansion(self):
        p, _ = resolve_config_dir("~/cfg", {})
        self.assertTrue(p.is_absolute())
        self.assertNotIn("~", str(p))


class EnvConfirmation(NAETestCase):
    def test_env_dir_requires_confirmation(self):
        env = {"CLAUDE_CONFIG_DIR": str(self.root)}
        from nae_installer import cli
        import contextlib
        import io
        with contextlib.redirect_stderr(io.StringIO()) as err, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["install"], environ=env), 2)
        self.assertIn("CLAUDE_CONFIG_DIR", err.getvalue())
        self.assertEqual(self.snapshot(include_backups=True), {})
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["install", "--dry-run"], environ=env), 0)
            self.assertEqual(cli.main(["install", "--yes"], environ=env), 0)
        self.assertTrue(self.exists("native-engineering/ENGINEERING.md"))


class Symlinks(NAETestCase):
    def setUp(self):
        super().setUp()
        if not symlinks_supported(self.tmp):
            self.skipTest("symlinks not available (Windows without Developer Mode?)")
        self.elsewhere = self.tmp / "elsewhere"
        self.elsewhere.mkdir()

    def assertRefused(self, *args):
        before = self.snapshot(include_backups=True)
        outside = sorted(os.listdir(str(self.elsewhere)))
        self.run_cli(*(args or ("install",)), expect=2)
        self.assertIn("symlink", self.last_err)
        self.assertEqual(before, self.snapshot(include_backups=True))
        self.assertEqual(outside, sorted(os.listdir(str(self.elsewhere))))

    def test_symlinked_agent_file(self):
        target = self.elsewhere / "impl.md"
        target.write_text("x")
        (self.root / "agents").mkdir()
        os.symlink(str(target), str(self.root / "agents" / "implementer.md"))
        self.assertRefused()

    def test_symlinked_agents_dir(self):
        os.symlink(str(self.elsewhere), str(self.root / "agents"), target_is_directory=True)
        self.assertRefused()

    def test_symlinked_native_engineering_dir(self):
        os.symlink(str(self.elsewhere), str(self.root / "native-engineering"),
                   target_is_directory=True)
        self.assertRefused()

    def test_symlinked_claude_md(self):
        target = self.elsewhere / "CLAUDE.md"
        target.write_text("dotfiles\n")
        os.symlink(str(target), str(self.root / "CLAUDE.md"))
        self.assertRefused()
        self.assertEqual(target.read_text(), "dotfiles\n")

    def test_symlinked_backup_dir(self):
        os.symlink(str(self.elsewhere), str(self.root / "nae-backups"), target_is_directory=True)
        self.assertRefused()

    def test_symlinked_config_root(self):
        real = self.tmp / "real-claude"
        real.mkdir()
        link = self.tmp / "linked-claude"
        os.symlink(str(real), str(link), target_is_directory=True)
        self.root = link
        self.run_cli("install", expect=2)
        self.assertEqual(os.listdir(str(real)), [])

    def test_symlink_refused_for_uninstall_and_rollback(self):
        self.run_cli("install", expect=0)
        os.unlink(str(self.root / "agents" / "implementer.md"))
        target = self.elsewhere / "impl.md"
        target.write_text("x")
        os.symlink(str(target), str(self.root / "agents" / "implementer.md"))
        self.assertRefused("uninstall")
        self.assertRefused("rollback")
        self.assertEqual(target.read_text(), "x")

    def test_unrelated_symlink_is_ignored(self):
        os.symlink(str(self.elsewhere), str(self.root / "skills"), target_is_directory=True)
        self.run_cli("install", expect=0)


@unittest.skipUnless(os.name == "nt", "Windows junctions")
class WindowsJunctions(NAETestCase):
    def test_junction_agents_dir_refused(self):
        elsewhere = self.tmp / "elsewhere"
        elsewhere.mkdir()
        link = self.root / "agents"
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(elsewhere)],
                           capture_output=True)
        if r.returncode != 0:
            self.skipTest("mklink /J unavailable")
        self.assertTrue(is_link_like(link))
        self.run_cli("install", expect=2)
        self.assertEqual(os.listdir(str(elsewhere)), [])


class UnusualPaths(NAETestCase):
    def test_spaces_and_unicode_in_config_path(self):
        self.root = self.tmp / "Dïr with spaces" / ".claude"
        self.run_cli("install", expect=0)
        self.run_cli("verify", expect=0)
        self.run_cli("uninstall", expect=0)

    def test_regular_file_where_dir_expected(self):
        self.write("agents", b"not a dir")
        self.run_cli("install", expect=2)


class EntryPoint(NAETestCase):
    def test_install_script_help_and_dry_run(self):
        r = subprocess.run([sys.executable, str(REPO / "install.py"), "--help"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertIn("install", r.stdout)
        r = subprocess.run([sys.executable, str(REPO / "install.py"), "install", "--dry-run",
                            "--config-dir", str(self.root)], capture_output=True, text=True,
                           cwd=str(self.tmp))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.snapshot(include_backups=True), {})
