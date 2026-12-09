"""Low-level file operations: hashing and atomic writes."""
from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_or_none(path: Path):
    try:
        with open(str(path), "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def sha256_file(path: Path):
    data = read_or_none(path)
    return None if data is None else sha256_bytes(data)


def default_file_mode() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return 0o666 & ~mask


def file_mode(path: Path):
    try:
        return os.stat(str(path)).st_mode & 0o7777
    except FileNotFoundError:
        return None


def _fsync_dir(path: Path) -> None:
    if os.name != "posix":
        return
    try:
        fd = os.open(str(path), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def atomic_write(path: Path, data: bytes, mode=None) -> None:
    """Write via a temp file in the same directory, fsync, then os.replace."""
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".nae-tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if mode is not None:
            try:
                os.chmod(tmp, mode)
            except OSError:
                pass
        os.replace(tmp, str(path))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    _fsync_dir(path.parent)


def remove_file(path: Path) -> None:
    try:
        os.unlink(str(path))
    except FileNotFoundError:
        pass


def make_private_dir(path: Path, exist_ok: bool = True) -> None:
    path.mkdir(mode=0o700, exist_ok=exist_ok)
    if os.name == "posix":
        os.chmod(str(path), 0o700)
