#!/usr/bin/env python
"""
REPO ROOT RESOLUTION
====================

The scientific modules live in `scientific/`, but every artifact they read and
write lives in `data/` at the repository root.  This module finds that root by
walking upward from this file until it sees a directory that contains `data/`.

Why this exists
---------------
Several modules originally resolved their root as `os.path.dirname(__file__)`.
That was correct while every script sat at the repository root, and wrong the
moment the modules were moved into `scientific/` -- they would have looked for
`scientific/data/`, found nothing, and either crashed or silently written a
second, divergent copy of the artifacts.  Walking upward is immune to where the
module itself is placed.

This changes NO scientific value.  It only decides which directory an existing,
already-computed number is read from and written to.

The nine S2/S3/S4 modules still hard-code an absolute ROOT string and were
deliberately left untouched.  They are unaffected by the move -- they already
resolved to the repository root -- and rewriting them is out of scope for this
restructure.  See scientific/README.md, "Known limitations".
"""

from __future__ import annotations

import os

#: Overrides discovery entirely. Useful for tests and for CI checkouts placed
#: somewhere other than the default layout.
ENV_VAR = "ECOBRAIN_ROOT"

#: Files that must be present for a directory to count as the repo root. Using a
#: content test rather than a name test means a stray `data` folder somewhere
#: above the project cannot be mistaken for the root.
SENTINELS = ("data", "scientific")


def repo_root() -> str:
    """Return the repository root: the nearest ancestor holding `data/`+`scientific/`."""
    override = os.environ.get(ENV_VAR)
    if override:
        return os.path.abspath(override)

    here = os.path.dirname(os.path.abspath(__file__))
    probe = here
    while True:
        if all(os.path.isdir(os.path.join(probe, s)) for s in SENTINELS):
            return probe
        parent = os.path.dirname(probe)
        if parent == probe:  # reached the drive root
            raise RuntimeError(
                f"could not locate the repository root above {here!r}: no ancestor "
                f"directory contains all of {SENTINELS}. Set {ENV_VAR} to point at it."
            )
        probe = parent


def data_dir(*parts: str) -> str:
    """Absolute path inside the repository's `data/` directory."""
    return os.path.join(repo_root(), "data", *parts)


if __name__ == "__main__":
    print(repo_root())