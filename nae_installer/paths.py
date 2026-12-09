"""Config-directory discovery and path-safety checks.

Safety model (v1.2): every path component from the Claude config root down to
a managed target must be a real directory or regular file. Symlinks, Windows
junctions and other reparse points are refused, and the operation aborts
before anything is written. Components above the config root (for example
macOS /var -> /private/var) are not inspected.
"""
from __future__ import annotations

import os
import stat
from pathlib import Path, PurePosixPath

from .errors import UnsafePathError

FILE_ATTRIBUTE_REPARSE_POINT = 0x400
_WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {
    "%s%d" % (n, i) for n in ("COM", "LPT") for i in range(1, 10)}


def resolve_config_dir(cli_value=None, environ=None):
    """Return (absolute config dir, source). Symlinks are not resolved."""
    environ = os.environ if environ is None else environ
    if cli_value:
        return Path(os.path.abspath(os.path.expanduser(cli_value))), "--config-dir"
    env = environ.get("CLAUDE_CONFIG_DIR")
    if env:
        return Path(os.path.abspath(os.path.expanduser(env))), "CLAUDE_CONFIG_DIR"
    return Path(os.path.abspath(str(Path.home() / ".claude"))), "default"


def validate_relpath(rel) -> PurePosixPath:
    """Accept only simple, relative, forward-slash paths without traversal."""
    if not isinstance(rel, str) or not rel or "\\" in rel or ":" in rel or "\x00" in rel:
        raise UnsafePathError("invalid managed path: %r" % (rel,))
    parts = rel.split("/")
    if rel.startswith("/") or any(p in ("", ".", "..") for p in parts):
        raise UnsafePathError("invalid managed path: %r" % (rel,))
    for p in parts:
        if (any(ord(ch) < 32 for ch in p) or p[-1] in ". " or
                p.split(".")[0].upper() in _WINDOWS_RESERVED):
            raise UnsafePathError("invalid managed path: %r" % (rel,))
    return PurePosixPath(rel)


def to_native(root: Path, rel) -> Path:
    return root.joinpath(*validate_relpath(rel).parts)


def is_link_like(path: Path) -> bool:
    """True for symlinks, junctions and any other reparse point."""
    try:
        st = os.lstat(str(path))
    except (FileNotFoundError, NotADirectoryError):
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    if getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT:
        return True
    isjunction = getattr(os.path, "isjunction", None)  # Python 3.12+
    if isjunction is not None and isjunction(str(path)):
        return True
    return False


def _check_one(path: Path, want: str) -> None:
    if is_link_like(path):
        raise UnsafePathError(
            "refusing to use a symlink, junction or reparse point: %s" % path)
    try:
        st = os.lstat(str(path))
    except FileNotFoundError:
        return
    except NotADirectoryError:
        raise UnsafePathError("a parent of this path is not a directory: %s" % path)
    if want == "dir" and not stat.S_ISDIR(st.st_mode):
        raise UnsafePathError("expected a directory: %s" % path)
    if want == "file" and not stat.S_ISREG(st.st_mode):
        raise UnsafePathError("expected a regular file: %s" % path)


def check_safe(root: Path, rel=None, kind: str = "file") -> None:
    """Validate root and every component of root/rel. kind: 'file' or 'dir'."""
    _check_one(root, "dir")
    if rel is None:
        return
    parts = validate_relpath(rel).parts
    cur = root
    for i, part in enumerate(parts):
        cur = cur / part
        _check_one(cur, kind if i == len(parts) - 1 else "dir")
