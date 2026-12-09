"""Load and verify the packaged payload and known historical releases."""
from __future__ import annotations

import json
from pathlib import Path

from . import claude_md
from .errors import IntegrityError
from .fsops import sha256_bytes
from .paths import validate_relpath

PKG_ROOT = Path(__file__).resolve().parent.parent


class PayloadFile:
    def __init__(self, target, component, imported, sha256, data):
        self.target = target
        self.component = component
        self.imported = imported
        self.sha256 = sha256
        self.data = data


class Payload:
    def __init__(self, version, files, compat):
        self.version = version
        self.files = files
        self.compat = compat  # list of {"version", "files", "claude_md_block"}

    def desired(self, rtk: bool):
        return [f for f in self.files if f.component == "core" or (rtk and f.component == "rtk")]

    def imports(self, rtk: bool):
        return [f.target for f in self.desired(rtk) if f.imported]

    def block(self, rtk: bool) -> str:
        return claude_md.build_block(self.imports(rtk))

    def targets(self):
        return [f.target for f in self.files]

    def known_hashes(self, rel):
        """All hashes NAE has ever shipped for rel (pristine content)."""
        out = {f.sha256 for f in self.files if f.target == rel}
        for c in self.compat:
            if rel in c["files"]:
                out.add(c["files"][rel])
        return out

    def known_blocks(self):
        out = {self.block(False), self.block(True)}
        out.update(c["claude_md_block"] for c in self.compat)
        return out


def load(root: Path = PKG_ROOT) -> Payload:
    try:
        meta = json.loads((root / "payload" / "payload.json").read_text("utf-8"))
        version = (root / "VERSION").read_text("utf-8").strip()
    except (OSError, ValueError) as e:
        raise IntegrityError("cannot read package payload: %s" % e)
    if meta.get("version") != version:
        raise IntegrityError("payload.json version %r does not match VERSION %r"
                             % (meta.get("version"), version))
    try:
        return _build(root, meta, version)
    except (KeyError, TypeError, ValueError, OSError) as e:
        raise IntegrityError("package payload or compat data is malformed: %s" % e)


def _build(root: Path, meta, version):
    files = []
    for entry in meta.get("files", []):
        target = entry["target"]
        validate_relpath(target)
        if entry.get("component") not in ("core", "rtk"):
            raise IntegrityError("bad component for %s" % target)
        src = root / "payload" / Path(*validate_relpath(target).parts)
        data = src.read_bytes()
        if sha256_bytes(data) != entry["sha256"]:
            raise IntegrityError("payload file %s does not match payload.json checksum"
                                 % target)
        files.append(PayloadFile(target, entry["component"], bool(entry.get("import")),
                                 entry["sha256"], data))
    compat = []
    for path in sorted((root / "compat").glob("*.json")):
        c = json.loads(path.read_text("utf-8"))
        for rel in c["files"]:
            validate_relpath(rel)
        compat.append(c)
    return Payload(version, files, compat)
