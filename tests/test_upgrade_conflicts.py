import json

from helpers import NAETestCase, PAYLOAD

from nae_installer.claude_md import block_imports

RTK_IMPORT = "native-engineering/RTK_OUTPUT.md"


class UpgradeFromV11(NAETestCase):
    def test_upgrade_v11_with_rtk(self):
        self.make_v11(rtk=True)
        before = self.snapshot()
        self.run_cli("install", expect=0)
        self.assertIn("v1.1", self.last_out)
        for p in (PAYLOAD / "agents").glob("*.md"):
            self.assertEqual(self.read("agents/" + p.name), before["agents/" + p.name])
        self.assertEqual(self.read("native-engineering/ENGINEERING.md"),
                         before["native-engineering/ENGINEERING.md"])
        for name in ("SUBAGENT_ROUTING.md", "RESOURCE_MANAGEMENT.md"):
            self.assertEqual(self.read("native-engineering/" + name),
                             (PAYLOAD / "native-engineering" / name).read_bytes())
        text = self.read("CLAUDE.md").decode()
        self.assertEqual(block_imports(text)[-1], RTK_IMPORT)
        self.assertTrue(text.endswith("\n@RTK.md\n"))
        self.assertEqual(self.read("settings.json"), before["settings.json"])
        self.assertEqual(self.read("RTK.md"), before["RTK.md"])
        self.run_cli("verify", expect=0)

    def test_upgrade_v11_without_rtk(self):
        self.make_v11(rtk=False)
        self.run_cli("install", expect=0)
        self.assertNotIn(RTK_IMPORT, block_imports(self.read("CLAUDE.md").decode()))
        self.assertFalse(self.exists(RTK_IMPORT))

    def test_modified_v11_agent_is_a_conflict(self):
        self.make_v11()
        self.write("agents/implementer.md", self.read("agents/implementer.md") + b"\nMine.\n")
        before = self.snapshot(include_backups=True)
        self.run_cli("install", expect=2)
        self.assertIn("agents/implementer.md", self.last_err)
        self.assertEqual(before, self.snapshot(include_backups=True))

    def test_replace_resolves_conflict(self):
        self.make_v11()
        self.write("agents/implementer.md", b"edited")
        self.run_cli("install", "--replace", "agents/implementer.md", expect=0)
        self.assertEqual(self.read("agents/implementer.md"),
                         (PAYLOAD / "agents/implementer.md").read_bytes())

    def test_keep_mine_resolves_conflict(self):
        self.make_v11()
        self.write("agents/implementer.md", b"edited")
        self.run_cli("install", "--keep-mine", expect=0)
        self.assertEqual(self.read("agents/implementer.md"), b"edited")
        man = json.loads(self.read("native-engineering/.nae-manifest.json"))
        self.assertIsNone(man["files"]["agents/implementer.md"])
        self.run_cli("verify", expect=0)

    def test_replace_rejects_unmanaged_path(self):
        self.run_cli("install", "--replace", "settings.json", expect=1)


class UpgradeFromV12(NAETestCase):
    CHANGED = ("native-engineering/SUBAGENT_ROUTING.md",
               "native-engineering/RESOURCE_MANAGEMENT.md")

    def test_pristine_upgrade_replaces_two_files(self):
        self.make_v12()
        before = self.snapshot()
        self.run_cli("install", expect=0)
        after = self.snapshot()
        for rel in self.CHANGED:
            self.assertEqual(after[rel], (PAYLOAD / rel).read_bytes())
            self.assertNotEqual(after[rel], before[rel])
        changed = {r for r in set(before) | set(after) if before.get(r) != after.get(r)}
        self.assertEqual(changed, set(self.CHANGED) | {"native-engineering/.nae-manifest.json"})
        self.assertEqual(before["CLAUDE.md"], after["CLAUDE.md"])
        man = json.loads(self.read("native-engineering/.nae-manifest.json"))
        self.assertEqual(man["nae_version"], "1.3.0")
        self.run_cli("verify", expect=0)

    def test_modified_v12_routing_is_a_conflict(self):
        self.make_v12()
        self.write("native-engineering/SUBAGENT_ROUTING.md",
                   self.read("native-engineering/SUBAGENT_ROUTING.md") + b"\nMine.\n")
        before = self.snapshot(include_backups=True)
        self.run_cli("install", expect=2)
        self.assertEqual(before, self.snapshot(include_backups=True))

    def test_rollback_restores_v12(self):
        self.make_v12()
        before = self.snapshot()
        self.run_cli("install", expect=0)
        self.run_cli("rollback", expect=0)
        self.assertEqual(before, self.snapshot())


class Conflicts(NAETestCase):
    def assertConflictNoWrites(self, *extra):
        before = self.snapshot(include_backups=True)
        self.run_cli("install", *extra, expect=2)
        self.assertEqual(before, self.snapshot(include_backups=True))

    def test_unknown_file_at_agent_path(self):
        self.write("agents/code-reviewer.md", "---\nname: code-reviewer\n---\nmine\n")
        self.assertConflictNoWrites()

    def test_unknown_file_at_instruction_path(self):
        self.write("native-engineering/ENGINEERING.md", "my own")
        self.assertConflictNoWrites()

    def test_duplicate_markers(self):
        self.write("CLAUDE.md", "# BEGIN native-engineering\n# END native-engineering\n"
                                "# BEGIN native-engineering\n")
        self.assertConflictNoWrites()

    def test_reversed_markers(self):
        self.write("CLAUDE.md", "# END native-engineering\n# BEGIN native-engineering\n")
        self.assertConflictNoWrites()

    def test_edited_block(self):
        self.write("CLAUDE.md", "# BEGIN native-engineering\n@my/own.md\n"
                                "# END native-engineering\n")
        self.assertConflictNoWrites()

    def test_corrupt_manifest(self):
        self.run_cli("install", expect=0)
        self.write("native-engineering/.nae-manifest.json", "{not json")
        self.assertConflictNoWrites()

    def test_manifest_with_traversal(self):
        self.run_cli("install", expect=0)
        man = json.loads(self.read("native-engineering/.nae-manifest.json"))
        man["files"]["../../outside.md"] = "0" * 64
        self.write("native-engineering/.nae-manifest.json", json.dumps(man))
        self.assertConflictNoWrites()

    def test_non_utf8_claude_md(self):
        self.write("CLAUDE.md", b"\xff\xfe\x00bad")
        self.assertConflictNoWrites()

    def test_modified_installed_file_on_upgrade(self):
        self.run_cli("install", expect=0)
        self.write("native-engineering/ENGINEERING.md", b"tweaked")
        self.assertConflictNoWrites()
