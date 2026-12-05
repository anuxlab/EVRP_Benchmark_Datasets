from __future__ import annotations

import os
import sys
from pathlib import Path


def cache_dir() -> Path:
    """Where `evrp fetch` stores data when the package was installed with pip (override with $EVRP_DATA_HOME)."""
    env = os.environ.get("EVRP_DATA_HOME")
    if env:
        return Path(env).expanduser().resolve()
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return (base / "evrp-bench").resolve()


def repo_root(explicit=None) -> Path:
    """Locate the data root: explicit arg > $EVRP_ROOT > repository checkout > pip data cache > current directory."""
    if explicit:
        return Path(explicit).resolve()
    env = os.environ.get("EVRP_ROOT")
    if env:
        return Path(env).resolve()
    here = Path(__file__).resolve().parents[2]
    if (here / "data" / "registry").exists():
        return here
    cache = cache_dir()
    if (cache / "data").exists():
        return cache
    return Path.cwd().resolve()
