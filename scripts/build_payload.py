#!/usr/bin/env python3
"""Regenerate payload/payload.json checksums after editing payload files.

Usage: python3 scripts/build_payload.py [--check]
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTRUCTIONS = [
    ("native-engineering/ENGINEERING.md", "core"),
    ("native-engineering/SUBAGENT_ROUTING.md", "core"),
    ("native-engineering/RESOURCE_MANAGEMENT.md", "core"),
    ("native-engineering/RTK_OUTPUT.md", "rtk"),
]


def build():
    files = [{"target": t, "component": c, "import": True} for t, c in INSTRUCTIONS]
    for p in sorted((ROOT / "payload" / "agents").glob("*.md")):
        files.append({"target": "agents/" + p.name, "component": "core", "import": False})
    for f in files:
        f["sha256"] = hashlib.sha256((ROOT / "payload" / f["target"]).read_bytes()).hexdigest()
    version = (ROOT / "VERSION").read_text().strip()
    return json.dumps({"version": version, "files": files}, indent=2) + "\n"


def main():
    out = build()
    path = ROOT / "payload" / "payload.json"
    if "--check" in sys.argv:
        if not path.exists() or path.read_text() != out:
            print("payload.json is out of date; run scripts/build_payload.py")
            return 1
        print("payload.json is up to date")
        return 0
    with open(str(path), "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print("wrote", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
