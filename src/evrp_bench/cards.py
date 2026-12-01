"""Dataset cards: one reviewable JSON file per registered dataset (data/cards/<ID>.json).

Cards are *generated* from the registry and acquisition/sources.json so there is a single
source of truth; ``check_cards`` fails if a committed card has drifted. Cards contain only
what those sources state - nothing is inferred.
"""
from __future__ import annotations

import json
from pathlib import Path

from .paths import repo_root
from .runner import DATASET_FOLDER_MAP

CARD_VERSION = 1
PARSERS = {"EVRP-001": "mavrovouniotis_evrp", "EVRP-002": "schneider_evrptw_tabular"}


def _sources(root: Path) -> dict:
    p = root / "acquisition" / "sources.json"
    return json.loads(p.read_text())["sources"] if p.exists() else {}


def build_card(ds: dict, registry: dict, sources: dict) -> dict:
    did = ds["dataset_id"]
    src = sources.get(did)
    cites = []
    for cid in ds.get("related_citation_ids", []):
        c = registry["citation_sources"].get(cid, {})
        cites.append({"id": cid, "doi": c.get("doi"), "title": c.get("title"),
                      "authors": c.get("authors"), "year": c.get("year"), "venue": c.get("venue"),
                      "url": c.get("url")})
    if src:
        licence = {"text": ds.get("licence_status"), "gate": src.get("license_gate"),
                   "redistribute": src.get("redistribute"), "evidence_url": src.get("license_evidence_url")}
        source = {"adapter": src.get("adapter"), "source_id": src.get("source_id"),
                  "version": src.get("version"), "url": src.get("source_url"),
                  "destination": src.get("destination")}
    else:  # locally supplied snapshot, no acquisition adapter
        licence = {"text": ds.get("licence_status"), "gate": "local_snapshot", "redistribute": None,
                   "evidence_url": None}
        source = {"adapter": None, "source_id": None, "version": ds.get("version"),
                  "url": ds.get("official_source_url"), "destination": ds.get("repository_folder")}
    return {
        "card_version": CARD_VERSION,
        "id": did,
        "name": ds["name"],
        "problem_families": ds.get("problem_families", []),
        "source": source,
        "doi": ds.get("dataset_doi"),
        "published_instances": ds.get("published_instance_count"),
        "key_parameters": ds.get("key_parameters", []),
        "compatibility": ds.get("compatibility", {}),
        "licence": licence,
        "citations": cites,
        "parser": PARSERS.get(did),
        "local": {"status": ds.get("local_status"), "instances": ds.get("local_instance_count"),
                  "folder": ds.get("repository_folder") or f"data/raw/{DATASET_FOLDER_MAP.get(did, '')}"},
        "notes": ds.get("notes"),
    }


def build_cards(root=None) -> dict:
    root = repo_root(root)
    registry = json.loads((root / "data/registry/evrp_dataset_registry.json").read_text())
    sources = _sources(root)
    return {d["dataset_id"]: build_card(d, registry, sources) for d in registry["datasets"]}


def _dump(card: dict) -> str:
    return json.dumps(card, indent=2, ensure_ascii=False, sort_keys=False) + "\n"


def write_cards(root=None) -> list:
    root = repo_root(root)
    out = root / "data" / "cards"
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for did, card in build_cards(root).items():
        p = out / f"{did}.json"
        p.write_text(_dump(card))
        written.append(p)
    return written


def load_cards(root=None) -> dict:
    root = repo_root(root)
    return {p.stem: json.loads(p.read_text()) for p in sorted((root / "data" / "cards").glob("EVRP-*.json"))}


def check_cards(root=None) -> list:
    """Return a list of drift errors (empty = cards match registry and sources)."""
    root = repo_root(root)
    expected = build_cards(root)
    actual = {p.stem: p.read_text() for p in (root / "data" / "cards").glob("EVRP-*.json")}
    errors = []
    for did, card in expected.items():
        if did not in actual:
            errors.append(f"{did}: card missing")
        elif actual[did] != _dump(card):
            errors.append(f"{did}: card out of date (run `evrp cards --write`)")
    for did in actual:
        if did not in expected:
            errors.append(f"{did}: card has no registry entry")
    return errors
