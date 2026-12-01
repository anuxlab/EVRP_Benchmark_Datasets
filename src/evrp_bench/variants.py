"""Problem-variant index across ALL local pools (EVRP registry + VRP-REP).

    from evrp_bench import list_variants, list_by_variant
    list_variants()                       # every variant code with counts per pool
    list_by_variant("VRPTW")              # local instances of that variant, any pool
    list_by_variant("E-VRPTW")            # e.g. the Schneider/Goeke EVRPTW files
"""
from __future__ import annotations

import json

from .paths import repo_root
from .vrprep import norm_variant, list_vrprep_instances, list_vrprep_variants, variant_glossary


def _evrp_families(root):
    reg = json.loads((root / "data/registry/evrp_dataset_registry.json").read_text())
    return {d["dataset_id"]: [norm_variant(f) for f in d.get("problem_families", [])] for d in reg["datasets"]}, reg


def list_variants(root=None, local_only=False) -> list:
    """One row per variant code: description and counts for each pool."""
    from .loader import list_instances
    root = repo_root(root)
    fam, reg = _evrp_families(root)
    gloss = {norm_variant(k): v.get("description") for k, v in variant_glossary(root).items()}
    rows = {}
    def row(code):
        return rows.setdefault(code, {"variant": code, "description": gloss.get(code),
                                      "evrp_datasets": 0, "evrp_local_instances": 0,
                                      "vrprep_catalogued_datasets": 0, "vrprep_catalogued_instances": 0,
                                      "vrprep_local_instances": 0})
    for d in reg["datasets"]:
        for code in fam[d["dataset_id"]]:
            row(code)["evrp_datasets"] += 1
    for info in list_instances(root=root):
        for code in fam.get(info.dataset_id, []):
            row(code)["evrp_local_instances"] += 1
    for r in list_vrprep_variants(root):
        x = row(r["variant"])
        x["vrprep_catalogued_datasets"] = r["catalogued_datasets"]
        x["vrprep_catalogued_instances"] = r["catalogued_instances"]
        x["vrprep_local_instances"] = r["local_instances"]
        x["description"] = x["description"] or r["description"]
    out = sorted(rows.values(), key=lambda r: r["variant"])
    for r in out:
        r["local_instances"] = r["evrp_local_instances"] + r["vrprep_local_instances"]
    return [r for r in out if r["local_instances"]] if local_only else out


def list_by_variant(variant: str, root=None, pool=None, max_instances=None) -> list:
    """Local instances of a variant from the EVRP corpus and/or VRP-REP, as uniform dicts."""
    from .loader import list_instances
    root = repo_root(root)
    code = norm_variant(variant)
    fam, _ = _evrp_families(root)
    out = []
    if pool in (None, "evrp"):
        for i in list_instances(root=root):
            if code in fam.get(i.dataset_id, []):
                out.append({"pool": "evrp", "id": i.id, "variant": code, "dataset": i.dataset_id, "path": i.path,
                            "size": i.customers, "time_windows": i.has_time_windows, "sha256": i.sha256})
    if pool in (None, "vrprep"):
        for i in list_vrprep_instances(variant=code, root=root):
            out.append({"pool": "vrprep", "id": i.id, "variant": code, "dataset": i.vrprep_id, "path": i.path,
                        "size": i.requests, "time_windows": i.time_windows, "sha256": i.sha256})
    return out[:max_instances] if max_instances else out
