"""VRP-REP support: variant-aware catalogue, naming convention, XML reader and local index.

Naming convention (the variant is part of every path and ID)::

    data/raw/vrp-rep/<VARIANT>/<vrprep-id>_<dataset-slug>/<instance>.xml
    instance id : VRPREP/<VARIANT>/<vrprep-id>/<instance-stem>      e.g. VRPREP/VRPTW/2014-0005/C101
    dataset id  : VRPREP-<vrprep-id>                                  e.g. VRPREP-2014-0005

``<VARIANT>`` is the normalised problem-variant code (upper case, e.g. CVRP, VRPTW, MDVRP). A dataset
that belongs to several variants is stored once, under its *primary* (first listed) variant; the
catalogue lists all its variants so it can be found under each.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

from .paths import repo_root

RAW_SUBDIR = Path("data") / "raw" / "vrp-rep"
CATALOGUE = Path("data") / "vrprep" / "catalogue.json"
SEED = Path("data") / "vrprep" / "seed_catalogue.json"
VARIANTS = Path("data") / "vrprep" / "variants.json"


# ---------------------------------------------------------------- naming
ALIASES = {"EVRPTW": "E-VRPTW"}   # spellings used interchangeably in the literature


def norm_variant(label: Optional[str]) -> str:
    """Normalise a variant label/slug to a folder-safe upper-case code ("vrptw" -> "VRPTW")."""
    if not label:
        return "UNCLASSIFIED"
    s = re.sub(r"[^A-Za-z0-9]+", "-", label.strip()).strip("-").upper()
    return ALIASES.get(s, s) if s else "UNCLASSIFIED"


def slugify(text: str, maxlen: int = 48) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s[:maxlen].strip("-") or "dataset"


def dataset_folder(vrprep_id: str, title: str, variant: str) -> Path:
    return RAW_SUBDIR / norm_variant(variant) / f"{vrprep_id}_{slugify(title)}"


def instance_id(variant: str, vrprep_id: str, stem: str) -> str:
    return f"VRPREP/{norm_variant(variant)}/{vrprep_id}/{stem}"


# ---------------------------------------------------------------- XML reader
def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _strip_ns(root):
    for el in root.iter():
        el.tag = _local(el.tag)
    return root


def _num(el, default=None):
    try:
        return float(el.text.strip())
    except Exception:
        return default


@dataclass
class VrpRepInstance:
    name: str
    path: str
    nodes: list = field(default_factory=list)          # {id,type,x,y}
    departure_nodes: list = field(default_factory=list)
    requests: list = field(default_factory=list)       # {id,node,quantity,service_time,tw:[start,end]|None}
    vehicle_profiles: list = field(default_factory=list)
    euclidean: bool = False
    features: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)

    @property
    def n_requests(self) -> int:
        return len(self.requests)

    def to_dict(self):
        return asdict(self)


def read_instance(path) -> VrpRepInstance:
    """Parse a VRP-REP instance file (specification 0.x) defensively; collect problems in ``errors``.

    Reads network/nodes, fleet/vehicle_profile and requests. Elements it does not know are kept
    out of the summary but never cause a failure by themselves.
    """
    path = Path(path)
    inst = VrpRepInstance(name=path.stem, path=str(path))
    try:
        root = _strip_ns(ET.parse(path).getroot())
    except ET.ParseError as e:
        inst.errors.append(f"XML_PARSE_ERROR: {e}")
        return inst
    if root.tag != "instance":
        inst.errors.append(f"ROOT_NOT_INSTANCE: <{root.tag}>")
    info = root.find("info")
    if info is not None and info.findtext("name"):
        inst.name = info.findtext("name").strip()
    net = root.find("network")
    if net is None or net.find("nodes") is None:
        inst.errors.append("MISSING_NETWORK_NODES")
    else:
        inst.euclidean = net.find("euclidean") is not None
        for n in net.find("nodes").findall("node"):
            inst.nodes.append({"id": n.get("id"), "type": n.get("type"),
                               "x": _num(n.find("cx")), "y": _num(n.find("cy"))})
    ids = [n["id"] for n in inst.nodes]
    if len(set(ids)) != len(ids):
        inst.errors.append("DUPLICATE_NODE_IDS")
    fleet = root.find("fleet")
    if fleet is None:
        inst.errors.append("MISSING_FLEET")
    else:
        for vp in fleet.findall("vehicle_profile"):
            dep = [d.text.strip() for d in vp.findall("departure_node") if d.text]
            arr = [a.text.strip() for a in vp.findall("arrival_node") if a.text]
            inst.departure_nodes += dep
            inst.vehicle_profiles.append({
                "type": vp.get("type"), "departure": dep, "arrival": arr,
                "capacity": _num(vp.find("capacity")), "max_travel_time": _num(vp.find("max_travel_time")),
                "speed_factor": _num(vp.find("speed_factor")),
                "has_custom": vp.find("custom") is not None,
                "limit": vp.get("number") or vp.findtext("number")})
    reqs = root.find("requests")
    if reqs is None:
        inst.errors.append("MISSING_REQUESTS")
    else:
        for r in reqs.findall("request"):
            tw = r.find("tw")
            window = None
            if tw is not None:
                window = [_num(tw.find("start")), _num(tw.find("end"))]
            inst.requests.append({"id": r.get("id"), "node": r.get("node"),
                                  "quantity": _num(r.find("quantity")),
                                  "service_time": _num(r.find("service_time")), "tw": window})
    node_ids = set(ids)
    for r in inst.requests:
        if r["node"] is not None and node_ids and r["node"] not in node_ids:
            inst.errors.append(f"REQUEST_NODE_MISSING: request {r['id']} -> node {r['node']}")
            break
    for d in inst.departure_nodes:
        if node_ids and d not in node_ids:
            inst.errors.append(f"DEPARTURE_NODE_MISSING: {d}")
            break
    inst.features = {
        "time_windows": any(r["tw"] for r in inst.requests),
        "capacity": any(v["capacity"] is not None for v in inst.vehicle_profiles),
        "multi_depot": len(set(inst.departure_nodes)) > 1,
        "heterogeneous_fleet": len(inst.vehicle_profiles) > 1,
        "custom_vehicle_data": any(v["has_custom"] for v in inst.vehicle_profiles),
        "euclidean": inst.euclidean,
    }
    return inst


# ---------------------------------------------------------------- catalogue
def _load(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def variant_glossary(root=None) -> dict:
    return _load(repo_root(root) / VARIANTS, {}).get("variants", {})


def load_catalogue(root=None) -> dict:
    """Harvested catalogue if present, else the seed catalogue (clearly marked as seed)."""
    root = repo_root(root)
    cat = _load(root / CATALOGUE, {"datasets": [], "origin": "empty"})
    if cat.get("datasets"):
        return cat
    return _load(root / SEED, {"datasets": [], "origin": "empty"})


def _local_instances(root: Path):
    base = root / RAW_SUBDIR
    if not base.exists():
        return []
    out = []
    for p in sorted(base.glob("*/*/**/*.xml")):
        rel = p.relative_to(base).parts
        variant, ds_dir = rel[0], rel[1]
        vid = ds_dir.split("_", 1)[0]
        out.append({"variant": variant, "dataset_folder": ds_dir, "vrprep_id": vid, "path": p,
                    "id": instance_id(variant, vid, p.stem)})
    return out


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


@dataclass(frozen=True)
class VrpRepInstanceInfo:
    id: str
    variant: str
    vrprep_id: str
    dataset_folder: str
    name: str
    path: str
    sha256: str
    nodes: int
    requests: int
    time_windows: bool
    capacity: bool
    multi_depot: bool
    valid: bool


def list_vrprep_instances(variant=None, dataset=None, requests=None, time_windows=None,
                          valid_only=False, max_instances=None, root=None) -> list:
    """List local VRP-REP instances, filtered by variant code, dataset id or parameters."""
    root = repo_root(root)
    v = norm_variant(variant) if variant else None
    out = []
    for e in _local_instances(root):
        if v and e["variant"] != v:
            continue
        if dataset and dataset not in (e["vrprep_id"], f"VRPREP-{e['vrprep_id']}", e["dataset_folder"]):
            continue
        inst = read_instance(e["path"])
        if requests:
            lo, hi = requests
            if (lo is not None and inst.n_requests < lo) or (hi is not None and inst.n_requests > hi):
                continue
        if time_windows is not None and inst.features.get("time_windows") != time_windows:
            continue
        if valid_only and inst.errors:
            continue
        out.append(VrpRepInstanceInfo(e["id"], e["variant"], e["vrprep_id"], e["dataset_folder"], inst.name,
                                      e["path"].relative_to(root).as_posix(), sha256_file(e["path"]),
                                      len(inst.nodes), inst.n_requests, bool(inst.features.get("time_windows")),
                                      bool(inst.features.get("capacity")), bool(inst.features.get("multi_depot")),
                                      not inst.errors))
        if max_instances and len(out) >= max_instances:
            break
    return out


def load_vrprep(iid: str, root=None) -> VrpRepInstance:
    root = repo_root(root)
    for e in _local_instances(root):
        if e["id"] == iid:
            return read_instance(e["path"])
    raise KeyError(f"{iid!r} not found locally")


def list_vrprep_datasets(variant=None, local_only=False, root=None) -> list:
    """Catalogued datasets (harvested, or seed if nothing harvested) with local instance counts."""
    root = repo_root(root)
    cat = load_catalogue(root)
    local = {}
    for e in _local_instances(root):
        local[e["vrprep_id"]] = local.get(e["vrprep_id"], 0) + 1
    v = norm_variant(variant) if variant else None
    out = []
    for d in cat.get("datasets", []):
        variants = [norm_variant(x) for x in d.get("variants", [])] or ["UNCLASSIFIED"]
        if v and v not in variants:
            continue
        n_local = local.get(d.get("vrprep_id"), 0)
        if local_only and not n_local:
            continue
        out.append({**d, "variants": variants, "primary_variant": variants[0], "local_instances": n_local})
    # local datasets not in the catalogue (e.g. added by hand) are still listed
    known = {d.get("vrprep_id") for d in cat.get("datasets", [])}
    for e in _local_instances(root):
        if e["vrprep_id"] not in known and (not v or e["variant"] == v):
            known.add(e["vrprep_id"])
            out.append({"vrprep_id": e["vrprep_id"], "title": e["dataset_folder"], "variants": [e["variant"]],
                        "primary_variant": e["variant"], "local_instances": local[e["vrprep_id"]],
                        "origin": "local_only"})
    return out


def list_vrprep_variants(root=None) -> list:
    """One row per variant code: description, catalogued datasets, local datasets and instances."""
    root = repo_root(root)
    gloss = variant_glossary(root)
    rows = {}
    def row(code):
        return rows.setdefault(code, {"variant": code, "description": gloss.get(code, {}).get("description"),
                                       "catalogued_datasets": 0, "catalogued_instances": 0,
                                       "local_instances": 0})
    for code in gloss:
        row(norm_variant(code))
    for d in list_vrprep_datasets(root=root):
        for code in d["variants"]:
            r = row(code)
            r["catalogued_datasets"] += 1
            r["catalogued_instances"] += d.get("instances") or 0
    for e in _local_instances(root):
        row(e["variant"])["local_instances"] += 1
    return sorted(rows.values(), key=lambda r: r["variant"])


def inventory_rows(root=None) -> list:
    root = repo_root(root)
    return [{"id": i.id, "variant": i.variant, "dataset": i.vrprep_id, "path": i.path, "sha256": i.sha256,
             "nodes": i.nodes, "requests": i.requests, "valid": i.valid}
            for i in list_vrprep_instances(root=root)]


def write_inventory(root=None):
    root = repo_root(root)
    rows = inventory_rows(root)
    out = root / "data" / "vrprep" / "inventory.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "variant", "dataset", "path", "sha256", "nodes", "requests", "valid"])
        w.writeheader()
        w.writerows(rows)
    return out


def licence_rows(root=None) -> list:
    """One row per stored VRP-REP dataset, read from its SOURCE.json."""
    root = repo_root(root)
    rows = []
    for f in sorted((root / RAW_SUBDIR).glob("*/*/SOURCE.json")):
        s = json.loads(f.read_text())
        rows.append({"vrprep_id": s["vrprep_id"], "title": s["title"], "variants": "|".join(s.get("variants", [])),
                     "licence_class": s.get("licence_class", "unknown"), "licence_text": " ".join((s.get("licence_text") or "").split()),
                     "licence_gate": s.get("licence_gate", ""), "complete": s.get("complete", True),
                     "files_stored": s.get("files_stored"), "item_url": s.get("item_url")})
    return rows


def write_licence_review(root=None):
    root = repo_root(root)
    rows = licence_rows(root)
    out = root / "data" / "vrprep" / "LICENCE_REVIEW.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["vrprep_id", "title", "variants", "licence_class", "licence_text", "licence_gate",
                                          "complete", "files_stored", "item_url"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return out


PLATFORM_BIBTEX = (
    "@inproceedings{mendoza2014vrprep,\n"
    "  author = {Mendoza, J. E. and Gu{\\'e}ret, C. and Hoskins, M. and Lobit, H. and Pillac, V. and Vidal, T. and Vigo, D.},\n"
    "  title = {{VRP-REP}: the vehicle routing community repository},\n"
    "  booktitle = {Third meeting of the EURO Working Group on Vehicle Routing and Logistics Optimization (VeRoLog)},\n"
    "  address = {Oslo, Norway},\n  year = {2014}\n}\n")


def citation_entries(root=None) -> list:
    """Attribution data for every stored dataset (from SOURCE.json)."""
    root = repo_root(root)
    out = []
    for f in sorted((root / RAW_SUBDIR).glob("*/*/SOURCE.json")):
        out.append(json.loads(f.read_text()) | {"_folder": f.parent.relative_to(root).as_posix()})
    return out


def bibtex_for_dataset(src: dict) -> str:
    vid = src["vrprep_id"]
    owner = (src.get("owner") or {}).get("name")
    note = f"VRP-REP dataset {vid}" + (f"; contributed by {owner}" if owner else "") + f"; retrieved {src.get('retrieved_utc', '')[:10]}"
    parts = [f"@misc{{vrprep{vid.replace('-', '')},\n  title = {{{src.get('alias') or src['title']}}},\n  howpublished = {{VRP-REP:{vid}}},\n"
             f"  note = {{{note}}},\n  url = {{{src['item_url']}}}\n}}\n"]
    for i, r in enumerate(src.get("references", [])):
        fields = [f"  title = {{{r.get('title') or r['text']}}}", f"  note = {{{' '.join((r.get('text') or '').split())}}}"]
        if r.get("doi"):
            fields.append(f"  doi = {{{r['doi']}}}")
        fields.append(f"  url = {{{r['url']}}}")
        parts.append(f"@misc{{vrprep{vid.replace('-', '')}ref{i + 1},\n" + ",\n".join(fields) + "\n}\n")
    return "\n".join(parts) + "\n" + PLATFORM_BIBTEX


def write_citations(root=None):
    """data/vrprep/CITATIONS.md: how to credit the platform, each dataset's owner and its publications."""
    root = repo_root(root)
    L = ["# Citations for the VRP-REP datasets stored here", "",
         "VRP-REP asks users to credit the platform and the people who contributed the data. Cite **all three levels**:", "",
         "1. **The platform** - J.E. Mendoza, C. Guéret, M. Hoskins, H. Lobit, V. Pillac, T. Vidal, D. Vigo. *VRP-REP: the vehicle routing "
         "community repository.* Third meeting of the EURO Working Group on Vehicle Routing and Logistics Optimization (VeRoLog), Oslo, 2014.",
         "2. **The dataset** - by its permanent id, e.g. *VRP-REP:2014-0001*, and its owner/alias as listed below.",
         "3. **The publication(s)** the dataset was proposed in (listed per dataset).", "",
         "Source: https://www.vrp-rep.org/faq.html. Machine-readable details: `SOURCE.json` in each dataset folder; BibTeX: `evrp vrprep cite <id>`.", "",
         "| VRP-REP-ID | Alias | Variants | Owner | Publications | Licence status |", "|---|---|---|---|---|---|"]
    for s in citation_entries(root):
        refs = "<br>".join((f"[{(r.get('text') or r.get('title') or '')[:160]}]({r['url']})" + (f" ([doi](https://doi.org/{r['doi']}))" if r.get("doi") else ""))
                           for r in s.get("references", [])) or "see dataset page"
        o = s.get("owner")
        owner = f"[{o['name']}]({o['url']})" if o else "see dataset page"
        L.append(f"| [{s['vrprep_id']}]({s['item_url']}) | {s.get('alias') or s['title']} | {', '.join(s.get('variants', []))} | {owner} | {refs} | {s.get('licence_class', 'unknown')} |")
    out = root / "data" / "vrprep" / "CITATIONS.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L) + "\n")
    return out
