"""The installation manifest records exactly what NAE wrote."""
from __future__ import annotations

import json
from pathlib import Path

from .errors import ConflictError
from .paths import to_native, validate_relpath

MANIFEST_REL = "native-engineering/.nae-manifest.json"
SCHEMA = 1


def load(root: Path):
    path = to_native(root, MANIFEST_REL)
    try:
        raw = path.read_text("utf-8")
    except FileNotFoundError:
        return None
    try:
        data = json.loads(raw)
        if data.get("schema") != SCHEMA or not isinstance(data.get("files"), dict):
            raise ValueError("unsupported schema")
        for rel, sha in data["files"].items():
            validate_relpath(rel)
            if sha is not None and not isinstance(sha, str):
                raise ValueError("bad checksum")
        for rel in data.get("created_dirs", []):
            validate_relpath(rel)
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise ConflictError(["%s is unreadable (%s); restore it from nae-backups or "
                             "remove it after review" % (MANIFEST_REL, e)])
    except Exception as e:  # UnsafePathError etc.
        raise ConflictError(["%s is invalid: %s" % (MANIFEST_REL, e)])
    return data


def semantic(data):
    """Manifest content without volatile fields, for idempotence checks."""
    if data is None:
        return None
    return {k: v for k, v in data.items() if k != "installed_at"}


def dump(data) -> bytes:
    return (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("utf-8")
