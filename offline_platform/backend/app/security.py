"""Filesystem containment helpers.

Every path that leaves the database or reaches the filesystem is resolved and checked against
an allowed root. Symlink escapes are rejected because ``realpath`` is used.
"""
from __future__ import annotations

import os
from pathlib import Path


class UnsafePath(ValueError):
    pass


def resolve_within(root: Path, candidate: str | Path) -> Path:
    root_real = Path(os.path.realpath(root))
    target = Path(os.path.realpath(Path(candidate)))
    if target != root_real and root_real not in target.parents:
        raise UnsafePath('path escapes the allowed root')
    return target


def resolve_relative(root: Path, relative: str) -> Path:
    if not relative or '\x00' in relative:
        raise UnsafePath('empty path')
    normalised = relative.replace('\\', '/')
    if normalised.startswith('/') or normalised.startswith('..'):
        raise UnsafePath('absolute or upward path')
    drive, _ = os.path.splitdrive(relative)
    if drive:
        raise UnsafePath('drive-prefixed path')
    return resolve_within(root, Path(root) / normalised)
