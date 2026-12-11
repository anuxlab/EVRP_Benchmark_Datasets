"""Download datasets from the GitHub repository into a local data folder (for pip-installed users).

    evrp fetch EVRP-002                 # one dataset
    evrp fetch --variant CVRP           # every stored dataset of a problem variant
    evrp fetch --all                    # everything stored in the repository

The folder mirrors the repository layout (``data/raw/...``), so after fetching, ``evrp list``, ``evrp by-variant`` and the
Python API work exactly as in a repository checkout.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

from .paths import cache_dir
from .vrprep import norm_variant

DEFAULT_BASE = "https://raw.githubusercontent.com/anuxlab/EVRP_Benchmark_Datasets/main"
SUPPORT_FILES = ["data/dataset_index.json", "data/registry/evrp_dataset_registry.json", "data/vrprep/variants.json"]
UA = "evrp-benchmark-datasets (+https://github.com/anuxlab/EVRP_Benchmark_Datasets)"


class FetchError(RuntimeError):
    pass


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise FetchError(f"HTTP {e.code} for {url}") from e
    except OSError as e:
        raise FetchError(f"cannot reach {url}: {e}") from e


def _save(base: str, rel: str, dest: Path, force=False) -> bool:
    target = dest / rel
    if target.exists() and not force:
        return False
    data = _get(f"{base.rstrip('/')}/{rel}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return True


def _matches(row: dict, targets: set) -> bool:
    ident = (row.get("dataset_id") or "").upper()
    return bool({ident, ident.replace("VRPREP-", "")} & targets)


def fetch(targets=(), variant=None, everything=False, base_url=None, dest=None, force=False, log=print) -> dict:
    """Fetch the index, then the data files of the selected datasets. Returns counts and the destination folder."""
    base, dest = base_url or DEFAULT_BASE, Path(dest) if dest else cache_dir()
    for rel in SUPPORT_FILES:
        try:
            _save(base, rel, dest, force=True)
        except FetchError:
            if rel.endswith("dataset_index.json"):
                raise
    index = json.loads((dest / "data/dataset_index.json").read_text(encoding="utf-8"))
    wanted = {t.upper() for t in targets}
    v = norm_variant(variant) if variant else None
    selected = [r for r in index if everything or (wanted and _matches(r, wanted)) or (v and norm_variant(r["variant_name"]) == v)]
    if not selected and not everything:
        known = sorted({r.get("dataset_id") for r in index if r.get("dataset_id")})
        raise FetchError(f"nothing matches {sorted(wanted) or variant!r}; known dataset ids: {', '.join(known[:12])} ...")
    files = sorted({f for r in selected for f in (r.get("files") or [])})
    new = 0
    for i, rel in enumerate(files, 1):
        if _save(base, rel, dest, force):
            new += 1
        if i % 200 == 0:
            log(f"  {i}/{len(files)} files")
    # listed-only datasets have no files, so they are not counted as fetched
    return {"destination": str(dest), "datasets": len({r.get("dataset_id") for r in selected if r.get("files")}), "files": len(files), "downloaded": new}
