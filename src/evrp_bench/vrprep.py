"""VRP-REP support: per-dataset folders, XML reader, catalogue and variant listing.

Every VRP-REP dataset has its own folder directly under ``data/raw/`` - like the other datasets - and the folder name carries
what you need to recognise it::

    data/raw/VRPREP_<VARIANT>_<vrprep-id>_<dataset-slug>/<original-file-name>.<ext>
    e.g.  data/raw/VRPREP_VRPTW_2014-0012_solomon-100/C101.xml

Instance id: ``VRPREP/<VARIANT>/<vrprep-id>/<file-name-without-extension>``. A dataset that belongs to several variants is stored
once, under its first variant; the catalogue (``data/vrprep/catalogue.json``) lists all of them. (Files stored directly in
``data/raw/`` as ``VRPREP_<VARIANT>_<id>_<name>.<ext>`` by earlier versions are still recognised; ``organize`` moves them.)
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET

from . import storage
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

from .paths import repo_root

RAW = Path("data") / "raw"
CATALOGUE = Path("data") / "vrprep" / "catalogue.json"
SEED = Path("data") / "vrprep" / "seed_catalogue.json"
VARIANTS = Path("data") / "vrprep" / "variants.json"
FLAT_RE = re.compile(r"^VRPREP_(?P<variant>[A-Z0-9][A-Z0-9\-]*?)_(?P<id>\d{4}-\d{4})_(?P<name>.+)\.(?P<ext>[A-Za-z0-9]+)$")      # earlier layout
FOLDER_RE = re.compile(r"^VRPREP_(?P<variant>[A-Z0-9][A-Z0-9\-]*?)_(?P<id>\d{4}-\d{4})(?:_(?P<slug>.+))?$")


# ---------------------------------------------------------------- naming
ALIASES = {"EVRPTW": "E-VRPTW"}   # spellings used interchangeably in the literature


def norm_variant(label: Optional[str]) -> str:
    """Normalise a variant label/slug to a file-name-safe upper-case code ("vrptw" -> "VRPTW")."""
    if not label:
        return "UNCLASSIFIED"
    s = re.sub(r"[^A-Za-z0-9]+", "-", label.strip()).strip("-").upper()
    return ALIASES.get(s, s) if s else "UNCLASSIFIED"


def slugify(text: str, maxlen: int = 48) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s[:maxlen].strip("-")


GENERIC_TITLES = {"", "dataset", "datasets", "item", "vrp-rep", "untitled"}
_LOWER_WORDS = {"et", "al", "and", "of", "the", "for", "de", "van", "von"}


def is_generic_title(title: Optional[str]) -> bool:
    """True for the placeholder heading every VRP-REP item page carries ("Dataset")."""
    t = re.sub(r"\s*\(.*?\)\s*$", "", (title or "")).strip().lower()
    return t in GENERIC_TITLES


def title_from_slug(slug: str) -> str:
    """'augerat-1995-set-b' -> 'Augerat 1995 Set B'; 'montoya-et-al-2017' -> 'Montoya et al. 2017'."""
    words = [w for w in re.split(r"[-_\s]+", slug or "") if w]
    out = [w.lower() if w.lower() in _LOWER_WORDS else (w if w.isupper() and len(w) > 1 else w.capitalize()) for w in words]
    text = " ".join(out)
    return re.sub(r"\bet al\b\.?", "et al.", text)


def better_title(title: Optional[str], download_urls=(), references=(), page_title: Optional[str] = None, vrprep_id: str = "") -> str:
    """A readable dataset name. The item pages of VRP-REP all use the heading "Dataset", so the name is taken from, in order:
    the heading (when it is not generic), the page <title> ("<name> - VRP-REP: ..."), the download file name, the first reference."""
    if not is_generic_title(title):
        return (title or "").strip()
    if page_title:
        head = re.sub(r"\s*-\s*VRP-REP.*$", "", page_title).strip()
        if not is_generic_title(head):
            return head
    for u in download_urls or ():
        stem = re.sub(r"\.(zip|tar|gz|tgz|rar|7z)$", "", str(u).rstrip("/").rsplit("/", 1)[-1], flags=re.I)
        if stem and not is_generic_title(stem):
            return title_from_slug(stem)
    for r in references or ():
        text = (r.get("text") if isinstance(r, dict) else str(r)) or ""
        head = text.split("|")[0].strip()
        if head:
            return head
    return vrprep_id or "Dataset"


def folder_name(variant: str, vrprep_id: str, title: str = "") -> str:
    """Folder of one dataset: VRPREP_<VARIANT>_<id>_<slug> (the slug is left out when the title is unknown)."""
    slug = slugify(title)
    return f"VRPREP_{norm_variant(variant)}_{vrprep_id}" + (f"_{slug}" if slug else "")


def parse_folder_name(name: str):
    m = FOLDER_RE.match(name)
    return m.groupdict() if m else None


def flat_name(variant: str, vrprep_id: str, name: str, ext: str) -> str:
    """File name used by earlier versions (file directly in data/raw)."""
    return f"VRPREP_{norm_variant(variant)}_{vrprep_id}_{name}.{ext.lstrip('.')}"


def parse_flat_name(filename: str):
    """-> {'variant','id','name','ext'} or None when the file is not a VRP-REP file."""
    m = FLAT_RE.match(filename)
    return m.groupdict() if m else None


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
        with storage.open_data(path) as fh:                   # plain, .gz or split files
            root = _strip_ns(ET.parse(fh).getroot())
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


# ---------------------------------------------------------------- catalogue and local files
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


def local_files(root=None) -> list:
    """Every VRP-REP file below data/raw: inside dataset folders, plus (legacy) files directly in data/raw."""
    base = repo_root(root) / RAW
    out = []
    if not base.exists():
        return out
    for p in sorted(base.iterdir()):
        if p.is_dir():
            info = parse_folder_name(p.name)
            if not info:
                continue
            for f in sorted(q for q in p.rglob("*") if q.is_file() and not storage.is_extra_part(q.name)):
                rel = f.relative_to(p)
                logical = Path(storage.logical_name(f.name))        # x.xml.gz / x.xml.gz.part001 -> x.xml
                stem = "-".join([*rel.parts[:-1], logical.stem])
                out.append({"variant": info["variant"], "id": info["id"], "name": stem, "ext": logical.suffix.lstrip("."),
                            "path": f, "folder": p.name})
        else:
            info = parse_flat_name(p.name)
            if info:
                out.append({**info, "path": p, "folder": None})
    return out


def local_ids(root=None) -> set:
    return {f["id"] for f in local_files(root)} | {
        parse_folder_name(p.name)["id"] for p in (repo_root(root) / RAW).glob("VRPREP_*") if p.is_dir() and parse_folder_name(p.name)}


def local_folders(root=None) -> dict:
    """{vrprep_id: folder name} for datasets stored in their own folder."""
    base = repo_root(root) / RAW
    out = {}
    for p in sorted(base.glob("VRPREP_*")) if base.exists() else []:
        info = parse_folder_name(p.name) if p.is_dir() else None
        if info:
            out[info["id"]] = p.name
    return out


def _local_instances(root: Path):
    out = []
    for f in local_files(root):
        if f["ext"].lower() == "xml":
            out.append({"variant": f["variant"], "vrprep_id": f["id"], "path": f["path"],
                        "id": instance_id(f["variant"], f["id"], f["name"]), "name": f["name"]})
    return out


@dataclass(frozen=True)
class VrpRepInstanceInfo:
    id: str
    variant: str
    vrprep_id: str
    name: str
    path: str
    nodes: int
    requests: int
    time_windows: bool
    capacity: bool
    multi_depot: bool
    valid: bool


def list_vrprep_instances(variant=None, dataset=None, requests=None, time_windows=None,
                          valid_only=False, max_instances=None, root=None) -> list:
    """List local VRP-REP XML instances, filtered by variant code, dataset id or parameters."""
    root = repo_root(root)
    v = norm_variant(variant) if variant else None
    out = []
    for e in _local_instances(root):
        if v and e["variant"] != v:
            continue
        if dataset and dataset not in (e["vrprep_id"], f"VRPREP-{e['vrprep_id']}"):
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
        out.append(VrpRepInstanceInfo(e["id"], e["variant"], e["vrprep_id"], e["name"], e["path"].relative_to(root).as_posix(),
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
    """Catalogued datasets (harvested, or seed if nothing harvested) with local file counts."""
    root = repo_root(root)
    cat = load_catalogue(root)
    local = {}
    for f in local_files(root):
        local[f["id"]] = local.get(f["id"], 0) + 1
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
    known = {d.get("vrprep_id") for d in cat.get("datasets", [])}
    for f in local_files(root):                                   # local files of datasets missing from the catalogue
        if f["id"] not in known and (not v or f["variant"] == v):
            known.add(f["id"])
            out.append({"vrprep_id": f["id"], "title": f["id"], "variants": [f["variant"]], "primary_variant": f["variant"],
                        "local_instances": local[f["id"]], "origin": "local_only"})
    return out


def list_vrprep_variants(root=None) -> list:
    """One row per variant code: description, catalogued datasets, local instances."""
    root = repo_root(root)
    gloss = variant_glossary(root)
    rows = {}

    def row(code):
        return rows.setdefault(code, {"variant": code, "description": gloss.get(code, {}).get("description"),
                                       "catalogued_datasets": 0, "catalogued_instances": 0, "local_instances": 0})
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
