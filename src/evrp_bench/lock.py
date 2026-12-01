"""Corpus lockfile: pin instance IDs and SHA-256 so a paper can state its exact corpus."""
from __future__ import annotations

import json
from pathlib import Path

from .loader import list_instances, sha256_file
from .paths import repo_root

LOCK_VERSION = 1


def _version(root: Path) -> str:
    v = root / "VERSION"
    return v.read_text().strip() if v.exists() else "unknown"


def make_lock(root=None, dataset=None) -> dict:
    """Deterministic (no timestamps) so the lock is diff-friendly and reproducible."""
    root = repo_root(root)
    cards = {}
    cdir = root / "data" / "cards"
    if cdir.exists():
        cards = {p.stem: json.loads(p.read_text()) for p in cdir.glob("EVRP-*.json")}
    infos = list_instances(dataset=dataset, root=root)
    insts = {i.id: {"sha256": i.sha256, "path": i.path, "format": i.source_format} for i in infos}
    used = sorted({i.dataset_id for i in infos if i.dataset_id})
    ds = {d: {"doi": cards.get(d, {}).get("doi"), "source_url": cards.get(d, {}).get("source", {}).get("url"),
              "licence": cards.get(d, {}).get("licence", {}).get("text")} for d in used}
    lock = {"lock_version": LOCK_VERSION, "evrp_bench_version": _version(root),
            "datasets": ds, "instances": dict(sorted(insts.items()))}
    if dataset is None:  # VRP-REP pool is pinned too (kept in a separate section)
        from .vrprep import list_vrprep_instances
        vp = list_vrprep_instances(root=root)
        if vp:
            lock["vrprep_instances"] = {i.id: {"sha256": i.sha256, "path": i.path, "variant": i.variant} for i in sorted(vp, key=lambda x: x.id)}
    return lock


def verify_lock(lock: dict, root=None) -> list:
    """Return a list of problems: missing files, hash mismatches (empty = lock verified)."""
    root = repo_root(root)
    problems = []
    for iid, meta in {**lock["instances"], **lock.get("vrprep_instances", {})}.items():
        p = root / meta["path"]
        if not p.exists():
            problems.append(f"{iid}: file missing ({meta['path']})")
        elif sha256_file(p) != meta["sha256"]:
            problems.append(f"{iid}: SHA-256 mismatch")
    return problems


def write_lock(path, root=None, dataset=None) -> dict:
    lock = make_lock(root, dataset)
    Path(path).write_text(json.dumps(lock, indent=2) + "\n")
    return lock
