"""Discovery and loading of local instances through one interface.

    from evrp_bench import list_instances, load
    infos = list_instances(dataset="EVRP-002", customers=(10, 100), time_windows=True)
    inst  = load("EVRP-002/c101C10")
"""
from __future__ import annotations

import fnmatch
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional

from .model import Instance, Node, Vehicle
from .paths import repo_root
from .parsers import parse_evrp, parse_solomon_evrptw, validate_record
from .registry import load_registry
from .runner import DATASET_FOLDER_MAP, inspect_file, parser_input_paths, attach_provenance


class InstanceNotFound(KeyError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass(frozen=True)
class InstanceInfo:
    id: str
    dataset_id: Optional[str]
    name: str
    source_format: str
    path: str
    sha256: str
    customers: int
    stations: int
    has_time_windows: bool
    battery_capacity: Optional[float]
    load_capacity: Optional[float]


def _dataset_for(rel: str) -> Optional[str]:
    for did, folder in DATASET_FOLDER_MAP.items():
        if folder in rel:
            return did
    return None


def _registry(root: Path) -> dict:
    p = root / "data" / "registry" / "evrp_dataset_registry.json"
    return load_registry(p) if p.exists() else {"datasets": [], "citation_sources": {}}


def _to_instance(rec: dict, path: Path, root: Path, registry: dict) -> Instance:
    rel = path.relative_to(root).as_posix()
    did = _dataset_for(rel)
    iid = f"{did}/{path.stem}" if did else f"UNMAPPED/{path.stem}"
    prov = attach_provenance({}, path, root / "data" / "raw", registry)["provenance"] if (root / "data" / "raw") in path.parents else {}
    if rec["format"] == "mavrovouniotis_evrp":
        coords = {c["id"]: c for c in rec["coordinates"]}
        dem = {d["id"]: d["demand"] for d in rec["demands"]}
        depot_id = rec["depots"][0]
        mk = lambda i: Node(id=i, x=coords[i]["x"], y=coords[i]["y"], demand=dem.get(i, 0.0))
        stations = tuple(mk(i) for i in rec["stations"])
        customers = tuple(mk(i) for i in dem if i != depot_id and i not in rec["depots"])
        veh = Vehicle(battery_capacity=rec["energy_capacity"], load_capacity=rec["capacity"],
                      consumption_rate=rec["energy_consumption"], fleet_size=rec["vehicles"])
        inst = Instance(iid, did, rec["name"], rec["format"], rel, sha256_file(path), mk(depot_id),
                        customers, stations, veh, False, prov,
                        {"optimal_value_or_bound": rec.get("optimal_value_or_bound"),
                         "metadata": rec.get("metadata", {})})
    else:
        mk = lambda n: Node(n["id"], n["x"], n["y"], n["demand"], n["ready_time"], n["due_date"], n["service_time"])
        depot = next(n for n in rec["nodes"] if n["type"] == "d")
        veh = Vehicle(battery_capacity=rec["battery_capacity_Q"], load_capacity=rec["vehicle_capacity_C"],
                      consumption_rate=rec["energy_consumption_rate_r"],
                      inverse_refueling_rate=rec["inverse_refueling_rate_g"], speed=rec["average_velocity_v"])
        inst = Instance(iid, did, rec["name"], rec["format"], rel, sha256_file(path), mk(depot),
                        tuple(mk(n) for n in rec["nodes"] if n["type"] == "c"),
                        tuple(mk(n) for n in rec["nodes"] if n["type"] == "f"),
                        veh, bool(rec["has_time_windows"]), prov,
                        {"time_window_horizon": rec.get("time_window_horizon")})
    return inst


def _paths(root: Path) -> dict:
    raw = root / "data" / "raw"
    out = {}
    for p in parser_input_paths(raw):
        did = _dataset_for(p.relative_to(root).as_posix())
        out[f"{did}/{p.stem}"] = p
    return out


def _load_one(iid: str, path: Path, root: Path, registry: dict) -> Instance:
    rec = inspect_file(path)
    if rec["validation"]["status"] != "passed":
        raise ValueError(f"{iid}: structural validation failed: {rec['validation']['errors']}")
    return _to_instance(rec, path, root, registry)


def load(instance_id: str, root=None) -> Instance:
    root = repo_root(root)
    paths = _paths(root)
    if instance_id not in paths:
        close = [k for k in paths if instance_id.lower() in k.lower()][:5]
        raise InstanceNotFound(f"{instance_id!r} not found locally" + (f"; did you mean {close}?" if close else ""))
    return _load_one(instance_id, paths[instance_id], root, _registry(root))


def _rng(v, lo_hi):
    if lo_hi is None:
        return True
    lo, hi = lo_hi
    return (lo is None or v >= lo) and (hi is None or v <= hi)


def list_instances(dataset=None, customers=None, stations=None, time_windows=None,
                   name=None, max_instances=None, root=None) -> list:
    """Filter local instances. ``customers``/``stations`` are (min, max) tuples (None = open)."""
    root = repo_root(root)
    registry = _registry(root)
    ds = {dataset} if isinstance(dataset, str) else set(dataset) if dataset else None
    infos = []
    for iid, p in sorted(_paths(root).items()):
        did = iid.split("/")[0]
        if ds and did not in ds:
            continue
        if name and not fnmatch.fnmatch(p.stem.lower(), name.lower()):
            continue
        inst = _load_one(iid, p, root, registry)
        if not _rng(inst.n_customers, customers) or not _rng(inst.n_stations, stations):
            continue
        if time_windows is not None and inst.has_time_windows != time_windows:
            continue
        infos.append(InstanceInfo(iid, did, inst.name, inst.source_format, inst.path, inst.sha256,
                                  inst.n_customers, inst.n_stations, inst.has_time_windows,
                                  inst.vehicle.battery_capacity, inst.vehicle.load_capacity))
        if max_instances and len(infos) >= max_instances:
            break
    return infos


def iter_instances(**filters) -> Iterator[Instance]:
    root = filters.get("root")
    for info in list_instances(**filters):
        yield load(info.id, root=root)
