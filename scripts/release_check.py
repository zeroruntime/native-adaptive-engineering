#!/usr/bin/env python3
"""Pre-release gate.

  python3 scripts/release_check.py         # release mode: every check must pass
  python3 scripts/release_check.py --dev   # CI mode: placeholders only warn

Checks: VERSION, payload.json and CHANGELOG agree; payload checksums match; no
COPYRIGHT_HOLDER or OWNER placeholders; the CHANGELOG entry has a release date.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDERS = {"COPYRIGHT_HOLDER": ["LICENSE"],
                "github.com/OWNER/": ["README.md", "CHANGELOG.md", "docs"]}


def main():
    dev = "--dev" in sys.argv
    errors, warnings = [], []
    version = (ROOT / "VERSION").read_text().strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        errors.append("VERSION %r is not MAJOR.MINOR.PATCH" % version)
    payload = json.loads((ROOT / "payload" / "payload.json").read_text())
    if payload.get("version") != version:
        errors.append("payload.json version %s != VERSION %s" % (payload.get("version"), version))
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_payload.py"), "--check"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        errors.append(r.stdout.strip())
    changelog = (ROOT / "CHANGELOG.md").read_text()
    m = re.search(r"^## \[%s\] - (.+)$" % re.escape(version), changelog, re.M)
    if not m:
        errors.append("CHANGELOG.md has no entry for %s" % version)
    elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", m.group(1).strip()):
        warnings.append("CHANGELOG entry for %s has no release date" % version)
    for token, places in PLACEHOLDERS.items():
        for place in places:
            paths = [ROOT / place] if (ROOT / place).is_file() else (ROOT / place).rglob("*.md")
            for p in paths:
                if token in p.read_text():
                    warnings.append("placeholder %r in %s" % (token, p.relative_to(ROOT)))
    for w in warnings:
        print("WARNING: " + w)
    for e in errors:
        print("ERROR: " + e)
    if errors or (warnings and not dev):
        print("Release check FAILED" + (" (warnings are fatal outside --dev)" if warnings else ""))
        return 1
    print("Release check passed%s." % (" (dev mode)" if dev else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
