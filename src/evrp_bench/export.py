"""Exporters and citation helpers."""
from __future__ import annotations

import json
import math

from .model import Instance, dist
from .paths import repo_root


def to_json(inst: Instance) -> str:
    return json.dumps(inst.to_dict(), indent=2, ensure_ascii=False)


def to_cvrp_vrplib(inst: Instance) -> str:
    """CVRP *relaxation* in VRPLIB/TSPLIB style: battery, stations and time windows are dropped.

    Useful for running a CVRP solver as a lower-bound-style baseline. It is NOT an EVRP
    model - the header says so. Distances are Euclidean (EDGE_WEIGHT_TYPE: EUC_2D, rounded
    by the reader per the TSPLIB convention).
    """
    v = inst.vehicle
    if v.load_capacity is None:
        raise ValueError("instance has no load capacity; cannot export as CVRP")
    nodes = [inst.depot, *inst.customers]
    lines = [f"NAME : {inst.name.rsplit('.', 1)[0]}",
             f"COMMENT : CVRP relaxation of {inst.id} (sha256 {inst.sha256[:12]}); battery, charging stations "
             "and time windows removed - not an EVRP instance",
             "TYPE : CVRP", f"DIMENSION : {len(nodes)}", "EDGE_WEIGHT_TYPE : EUC_2D",
             f"CAPACITY : {int(v.load_capacity) if float(v.load_capacity).is_integer() else v.load_capacity}",
             "NODE_COORD_SECTION"]
    lines += [f"{i + 1} {n.x:g} {n.y:g}" for i, n in enumerate(nodes)]
    lines.append("DEMAND_SECTION")
    lines += [f"{i + 1} {n.demand:g}" for i, n in enumerate(nodes)]
    lines += ["DEPOT_SECTION", "1", "-1", "EOF"]
    return "\n".join(lines) + "\n"


def _bib_key(prefix: str, s: str) -> str:
    return prefix + "".join(ch for ch in s.lower() if ch.isalnum())[:24]


def bibtex_for(inst_or_dataset_id, root=None) -> str:
    """BibTeX for the dataset record and its related papers, from the registry."""
    root = repo_root(root)
    reg = json.loads((root / "data/registry/evrp_dataset_registry.json").read_text())
    did = inst_or_dataset_id.id.split("/")[0] if hasattr(inst_or_dataset_id, "id") else inst_or_dataset_id.split("/")[0]
    ds = next((d for d in reg["datasets"] if d["dataset_id"] == did), None)
    if ds is None:
        raise KeyError(f"unknown dataset {did}")
    entries = []
    if ds.get("dataset_doi"):
        entries.append(f"@misc{{{_bib_key('data', did)},\n  title = {{{ds['name']}}},\n"
                       f"  note = {{Dataset {did}; {ds.get('version') or 'version not stated'}}},\n"
                       f"  doi = {{{ds['dataset_doi']}}},\n  url = {{{ds['official_source_url']}}}\n}}")
    for cid in ds.get("related_citation_ids", []):
        c = reg["citation_sources"][cid]
        fields = [f"  title = {{{c['title']}}}"]
        if c.get("authors"):
            fields.append(f"  author = {{{c['authors'].replace(', ', ' and ')}}}")
        if c.get("year"):
            fields.append(f"  year = {{{c['year']}}}")
        if c.get("venue"):
            fields.append(f"  note = {{{c['venue']}}}")
        if c.get("doi"):
            fields.append(f"  doi = {{{c['doi']}}}")
        if c.get("url"):
            fields.append(f"  url = {{{c['url']}}}")
        entries.append(f"@misc{{{_bib_key(cid.lower(), c['title'])},\n" + ",\n".join(fields) + "\n}")
    return "\n\n".join(entries) + "\n"
