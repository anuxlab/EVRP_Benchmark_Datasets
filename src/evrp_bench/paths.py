from __future__ import annotations
import os
from pathlib import Path


def repo_root(explicit=None) -> Path:
    """Locate the repository root: explicit arg > $EVRP_ROOT > source checkout > cwd."""
    if explicit:
        return Path(explicit).resolve()
    env = os.environ.get("EVRP_ROOT")
    if env:
        return Path(env).resolve()
    here = Path(__file__).resolve().parents[2]
    if (here / "data" / "registry").exists():
        return here
    return Path.cwd().resolve()
