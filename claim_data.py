"""Hand the data folders to Betty before the server starts.

The container starts as root. This program takes no path arguments. It does
not follow links, and a link swapped in while it walks is left alone. The
start command then drops to Betty for good. Nothing in the image is setuid.
"""

from __future__ import annotations

import os
import stat

BETTY = 10001
PATHS = ("/data", "/token", "/app/data")


def _open_dir(path: str) -> int | None:
    try:
        return os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        return None


def _claim_tree(dirfd: int, device: int) -> None:
    for name in os.listdir(dirfd):
        try:
            info = os.stat(name, dir_fd=dirfd, follow_symlinks=False)
        except OSError:
            continue
        if stat.S_ISLNK(info.st_mode) or info.st_dev != device:
            continue
        if stat.S_ISDIR(info.st_mode):
            child = _open_dir_at(dirfd, name)
            if child is None:
                continue
            try:
                os.fchown(child, BETTY, BETTY)
                os.fchmod(child, info.st_mode | 0o700)
                _claim_tree(child, device)
            finally:
                os.close(child)
            continue
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            continue
        try:
            filefd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=dirfd)
        except OSError:
            continue
        try:
            os.fchown(filefd, BETTY, BETTY)
            os.fchmod(filefd, info.st_mode | 0o600)
        finally:
            os.close(filefd)


def _open_dir_at(dirfd: int, name: str) -> int | None:
    try:
        return os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=dirfd)
    except OSError:
        return None


def _claim(path: str) -> None:
    info = None
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        try:
            os.mkdir(path, 0o700)
        except FileExistsError:
            pass
    else:
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            return
    handle = _open_dir(path)
    if handle is None:
        return
    try:
        held = os.fstat(handle)
        if not stat.S_ISDIR(held.st_mode):
            return
        os.fchown(handle, BETTY, BETTY)
        os.fchmod(handle, held.st_mode | 0o700)
        _claim_tree(handle, held.st_dev)
    finally:
        os.close(handle)


def main() -> int:
    for path in PATHS:
        _claim(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
