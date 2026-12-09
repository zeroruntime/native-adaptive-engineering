"""Permanent, private backups under <config>/nae-backups/<id>/.

Each backup has backup.json recording, per affected path: whether it existed,
its checksum, size and permission bits before the operation, and its checksum
after the operation (used to detect later user edits before a rollback).
Backups are never deleted automatically.
"""
from __future__ import annotations

import datetime
import json
import os
import re
from pathlib import Path

from . import fsops
from .errors import IntegrityError, UnsafePathError
from .paths import check_safe, to_native, validate_relpath

BACKUP_DIR = "nae-backups"
ID_RE = re.compile(r"\d{8}T\d{12}Z")
SCHEMA = 1


class Backup:
    def __init__(self, root: Path, bid: str, data: dict):
        self.root = root
        self.id = bid
        self.data = data

    @property
    def dir(self) -> Path:
        return self.root / BACKUP_DIR / self.id

    def save(self) -> None:
        fsops.atomic_write(self.dir / "backup.json",
                           (json.dumps(self.data, indent=2, sort_keys=True) + "\n").encode(),
                           mode=0o600)

    def stored(self, entry) -> bytes:
        path = self.dir.joinpath("files", *validate_relpath(entry["path"]).parts)
        check_safe(self.dir, "files/" + entry["path"])
        data = fsops.read_or_none(path)
        if data is None or fsops.sha256_bytes(data) != entry.get("sha256"):
            raise IntegrityError("backup %s: stored copy of %s is missing or corrupt"
                                 % (self.id, entry["path"]))
        return data


def _new_id_dir(base: Path) -> str:
    """Create a fresh, private backup directory; never reuse an existing one."""
    while True:
        bid = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        try:
            fsops.make_private_dir(base / bid, exist_ok=False)
            return bid
        except FileExistsError:
            continue


def _utcnow() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def create(root: Path, version: str, operation: str, rels, created_dirs) -> Backup:
    check_safe(root, BACKUP_DIR, kind="dir")
    base = root / BACKUP_DIR
    fsops.make_private_dir(base)
    bid = _new_id_dir(base)
    b = Backup(root, bid, {
        "schema": SCHEMA, "id": bid, "nae_version": version, "operation": operation,
        "created_at": _utcnow(), "complete": False, "failed": False,
        "created_dirs": list(created_dirs), "entries": [],
    })
    for rel in rels:
        src = to_native(root, rel)
        data = fsops.read_or_none(src)
        entry = {"path": rel, "existed": data is not None}
        if data is not None:
            entry.update(sha256=fsops.sha256_bytes(data), size=len(data),
                         mode=fsops.file_mode(src))
            dest = b.dir.joinpath("files", *validate_relpath(rel).parts)
            cur = b.dir
            for part in ["files"] + list(validate_relpath(rel).parts[:-1]):
                cur = cur / part
                fsops.make_private_dir(cur)
            fsops.atomic_write(dest, data, mode=0o600)
        b.data["entries"].append(entry)
    b.save()
    return b


def finalize(b: Backup) -> None:
    for entry in b.data["entries"]:
        entry["after_sha256"] = fsops.sha256_file(to_native(b.root, entry["path"]))
    b.data["complete"] = True
    b.save()


def list_backups(root: Path):
    base = root / BACKUP_DIR
    check_safe(root, BACKUP_DIR, kind="dir")
    if not base.is_dir():
        return []
    out = []
    for child in sorted(os.listdir(str(base))):
        if ID_RE.fullmatch(child):
            try:
                out.append(load(root, child))
            except Exception as e:  # report but keep listing
                out.append(Backup(root, child, {"error": str(e)}))
    return out


def load(root: Path, bid: str, allowed_files=None, allowed_dirs=None) -> Backup:
    if not isinstance(bid, str) or not ID_RE.fullmatch(bid):
        raise UnsafePathError("invalid backup id: %r" % (bid,))
    check_safe(root, BACKUP_DIR + "/" + bid, kind="dir")
    check_safe(root, BACKUP_DIR + "/" + bid + "/backup.json", kind="file")
    path = root / BACKUP_DIR / bid / "backup.json"
    try:
        data = json.loads(path.read_text("utf-8"))
        if data.get("schema") != SCHEMA or data.get("id") != bid:
            raise ValueError("unsupported or mismatched backup manifest")
        for entry in data["entries"]:
            validate_relpath(entry["path"])
            if allowed_files is not None and entry["path"] not in allowed_files:
                raise UnsafePathError("backup %s names a path NAE does not manage: %r"
                                      % (bid, entry["path"]))
        for rel in data.get("created_dirs", []):
            validate_relpath(rel)
            if allowed_dirs is not None and rel not in allowed_dirs:
                raise UnsafePathError("backup %s names a directory NAE does not manage: %r"
                                      % (bid, rel))
    except UnsafePathError:
        raise
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise IntegrityError("backup %s is unreadable: %s" % (bid, e))
    return Backup(root, bid, data)


def restore_all(b: Backup) -> None:
    """Unconditionally put every entry back to its recorded 'before' state.

    Used for automatic recovery after a failed operation. Every entry is
    attempted even if an earlier one fails; errors are reported together."""
    errors = []
    for entry in b.data["entries"]:
        rel = entry["path"]
        try:
            check_safe(b.root, rel)
            target = to_native(b.root, rel)
            if entry["existed"]:
                _ensure_parents(b.root, rel)
                fsops.atomic_write(target, b.stored(entry), mode=entry.get("mode"))
            else:
                fsops.remove_file(target)
        except Exception as e:  # keep restoring the rest
            errors.append("%s: %s" % (rel, e))
    try:
        remove_empty_dirs(b.root, b.data.get("created_dirs", []))
    except Exception as e:
        errors.append("directory cleanup: %s" % e)
    if errors:
        raise IntegrityError("could not restore: " + "; ".join(errors))


def _ensure_parents(root: Path, rel) -> None:
    parts = validate_relpath(rel).parts[:-1]
    for i in range(1, len(parts) + 1):
        sub = "/".join(parts[:i])
        check_safe(root, sub, kind="dir")
        to_native(root, sub).mkdir(exist_ok=True)


def remove_empty_dirs(root: Path, rels) -> None:
    for rel in sorted(rels, key=lambda r: r.count("/"), reverse=True):
        check_safe(root, rel, kind="dir")
        path = to_native(root, rel)
        try:
            path.rmdir()
        except OSError:
            pass  # missing or not empty: leave it
