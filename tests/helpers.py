"""Shared test helpers. Every test runs against a throwaway config directory."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from nae_installer import cli  # noqa: E402
from nae_installer.claude_md import block_imports, build_block  # noqa: E402

PAYLOAD = REPO / "payload"
V11_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "v1.1"
V12_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "v1.2"
COMPAT = REPO / "compat"
V11_IMPORTS = ["native-engineering/ENGINEERING.md", "native-engineering/SUBAGENT_ROUTING.md",
               "native-engineering/RESOURCE_MANAGEMENT.md"]
SETTINGS = {
    "model": "opus",
    "permissions": {"allow": ["Bash(git status)"], "deny": ["Read(./.env)"]},
    "hooks": {
        "SessionStart": [{"hooks": [{"type": "command", "command": "echo hello"}]}],
        "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command",
                                                      "command": "rtk hook claude"}]}],
    },
}


def symlinks_supported(tmp: Path) -> bool:
    try:
        os.symlink(str(tmp), str(tmp / ".probe-link"), target_is_directory=True)
    except (OSError, NotImplementedError, AttributeError):
        return False
    os.unlink(str(tmp / ".probe-link"))
    return True


class NAETestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="nae-test-"))
        self.root = self.tmp / "home" / ".claude"
        self.root.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, str(self.tmp), True)

    # ----- running the CLI -----
    def run_cli(self, *args, environ=None, expect=None):
        argv = list(args)
        if argv and argv[0] not in ("--help",) and "--config-dir" not in argv:
            argv[1:1] = ["--config-dir", str(self.root)]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv, environ=environ if environ is not None else {})
        self.last_out, self.last_err = out.getvalue(), err.getvalue()
        if expect is not None:
            self.assertEqual(code, expect, "exit %s\nstdout:\n%s\nstderr:\n%s"
                             % (code, self.last_out, self.last_err))
        return code

    # ----- building config trees -----
    def write(self, rel, data):
        path = self.root.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, str):
            data = data.encode("utf-8")
        path.write_bytes(data)
        return path

    def read(self, rel):
        return self.root.joinpath(*rel.split("/")).read_bytes()

    def exists(self, rel):
        return self.root.joinpath(*rel.split("/")).exists()

    def add_user_config(self, claude_md="# My rules\n\nBe concise.\n", rtk=True):
        """Unrelated user configuration that NAE must never change."""
        self.write("settings.json", json.dumps(SETTINGS, indent=2) + "\n")
        self.write("agents/my-own-agent.md",
                   "---\nname: my-own-agent\ndescription: mine\n---\n\nHello.\n")
        self.write("skills/demo/SKILL.md", "---\nname: demo\n---\nbody\n")
        if rtk:
            self.write("RTK.md", "# Command output\n\nrtk generated\n")
            claude_md = claude_md + "\n@RTK.md\n"
        if claude_md is not None:
            self.write("CLAUDE.md", claude_md)

    def make_v11(self, rtk=True, extra_claude=""):
        """Recreate a NAE v1.1 installation exactly as install.py v1.1 left it."""
        self.write("native-engineering/ENGINEERING.md",
                   (PAYLOAD / "native-engineering" / "ENGINEERING.md").read_bytes())
        for name in ("SUBAGENT_ROUTING.md", "RESOURCE_MANAGEMENT.md"):
            self.write("native-engineering/" + name,
                       (V11_FIXTURE / "native-engineering" / name).read_bytes())
        for p in sorted((PAYLOAD / "agents").glob("*.md")):
            self.write("agents/" + p.name, p.read_bytes())
        text = "\n" + build_block(V11_IMPORTS) + "\n" + extra_claude
        if rtk:
            text += "\n@RTK.md\n"
            self.write("RTK.md", "# Command output\n\nrtk generated\n")
        self.write("CLAUDE.md", text)
        self.write("settings.json", json.dumps(SETTINGS, indent=2) + "\n")

    def make_v12(self, rtk=True):
        """Recreate a NAE v1.2.0 installation (payload files + the 2 v1.2 fixtures)."""
        compat = json.loads((COMPAT / "v1.2.0.json").read_text())
        block = compat["claude_md_block"]
        if not rtk:
            block = build_block([i for i in block_imports(block)
                                 if not i.endswith("RTK_OUTPUT.md")])
        files = {}
        for rel, sha in compat["files"].items():
            if not rtk and rel.endswith("RTK_OUTPUT.md"):
                continue
            files[rel] = sha
            if rel == "native-engineering/SUBAGENT_ROUTING.md":
                data = (V11_FIXTURE / "native-engineering" / "SUBAGENT_ROUTING.md").read_bytes()
            elif rel == "native-engineering/RESOURCE_MANAGEMENT.md":
                data = (V12_FIXTURE / "native-engineering" / "RESOURCE_MANAGEMENT.md").read_bytes()
            else:
                data = (PAYLOAD / rel).read_bytes()
            self.write(rel, data)
        man = {"schema": 1, "nae_version": "1.2.0", "rtk": rtk, "files": files,
               "claude_md_block_sha": hashlib.sha256(block.encode()).hexdigest(),
               "claude_md_created": False, "created_dirs": []}
        self.write("native-engineering/.nae-manifest.json",
                   json.dumps(man, indent=2, sort_keys=True) + "\n")
        text = "\n" + block + "\n"
        if rtk:
            text += "\n@RTK.md\n"
            self.write("RTK.md", "# Command output\n\nrtk generated\n")
        self.write("CLAUDE.md", text)
        self.write("settings.json", json.dumps(SETTINGS, indent=2) + "\n")

    def snapshot(self, include_backups=False):
        """Map of relative path -> bytes for every file under root."""
        out = {}
        for dirpath, dirnames, filenames in os.walk(str(self.root)):
            rel_dir = os.path.relpath(dirpath, str(self.root)).replace(os.sep, "/")
            if not include_backups and (rel_dir == "nae-backups"
                                        or rel_dir.startswith("nae-backups/")):
                continue
            for f in filenames:
                rel = f if rel_dir == "." else rel_dir + "/" + f
                with open(os.path.join(dirpath, f), "rb") as fh:
                    out[rel] = fh.read()
        return out

    def dirs(self):
        out = set()
        for dirpath, dirnames, _ in os.walk(str(self.root)):
            for d in dirnames:
                p = os.path.relpath(os.path.join(dirpath, d), str(self.root))
                out.add(p.replace(os.sep, "/"))
        return out

    def backups(self):
        base = self.root / "nae-backups"
        return sorted(os.listdir(str(base))) if base.exists() else []

    def assertUnchanged(self, before, rels=None):
        after = self.snapshot()
        if rels is None:
            self.assertEqual(before, after)
        else:
            for rel in rels:
                self.assertEqual(before.get(rel), after.get(rel), rel)
