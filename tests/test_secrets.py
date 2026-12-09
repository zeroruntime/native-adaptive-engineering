"""The repository must never contain credentials or machine-specific data.

Patterns are assembled from fragments so this file does not match itself.
"""
import os
import re
import unittest

from helpers import REPO

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "build", "dist"}
PATTERNS = {
    "macOS home path": re.compile("/" + "Users/[A-Za-z0-9._-]+/"),
    "Linux home path": re.compile("/" + "home/[a-z0-9._-]+/"),
    "Windows home path": re.compile(r"[A-Za-z]:\\" + r"Users\\", re.I),
    "email address": re.compile(r"(?<![\\A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+" + "@" +
                                r"(?!example\.(?:com|org)\b)(?!anthropic\.com\b)"
                                r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*"
                                r"\.(?!(?:md|py|json|txt|sh|yml|yaml)\b)[A-Za-z]{2,}\b"),
    "Anthropic key": re.compile("sk-" + "ant-[A-Za-z0-9_-]{10,}"),
    "OpenAI-style key": re.compile("sk-" + "[A-Za-z0-9]{32,}"),
    "AWS key": re.compile("AK" + "IA[0-9A-Z]{16}"),
    "GitHub token": re.compile("gh" + "[pousr]_[A-Za-z0-9]{30,}"),
    "private key": re.compile("-----BEGIN " + "[A-Z ]*PRIVATE KEY-----"),
    "bearer token": re.compile("Bearer " + "[A-Za-z0-9._-]{20,}"),
}
FORBIDDEN_NAMES = {"settings.json", "settings.local.json", ".credentials.json",
                   "credentials.json", ".env", "history.jsonl", ".claude.json"}


def repo_files():
    for dirpath, dirnames, filenames in os.walk(str(REPO)):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            yield os.path.join(dirpath, f)


class Secrets(unittest.TestCase):
    def test_no_secret_or_personal_patterns(self):
        hits = []
        for path in repo_files():
            try:
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
            except (UnicodeDecodeError, OSError):
                continue
            for label, pat in PATTERNS.items():
                for m in pat.finditer(text):
                    hits.append("%s: %s (%s)" % (os.path.relpath(path, str(REPO)), label,
                                                 m.group(0)[:12] + "..."))
        self.assertEqual(hits, [])

    def test_no_forbidden_files(self):
        found = [p for p in repo_files() if os.path.basename(p) in FORBIDDEN_NAMES]
        self.assertEqual(found, [])

    def test_no_backup_or_session_dirs(self):
        for dirpath, dirnames, _ in os.walk(str(REPO)):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for d in dirnames:
                self.assertFalse(d == "nae-backups" or d.startswith(".claude-backup-")
                                 or d in ("projects", "sessions", "shell-snapshots"), d)
