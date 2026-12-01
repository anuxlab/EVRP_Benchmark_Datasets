"""Canonical, source-preserving instance model.

The canonical model is a *view* over parser records: it never invents data. Fields
a source does not define stay ``None`` (missing is not zero).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass(frozen=True)
class Node:
    id: str
    x: float
    y: float
    demand: float = 0.0
    ready: Optional[float] = None      # time-window opening, if the source defines it
    due: Optional[float] = None        # time-window closing, if the source defines it
    service: Optional[float] = None    # service time, if the source defines it


@dataclass(frozen=True)
class Vehicle:
    battery_capacity: Optional[float]            # Q
    load_capacity: Optional[float]               # C
    consumption_rate: Optional[float]            # energy per unit distance (h / r)
    inverse_refueling_rate: Optional[float] = None   # g: time per unit energy (linear charging)
    speed: Optional[float] = None                # v
    fleet_size: Optional[int] = None             # only if the source states it


@dataclass(frozen=True)
class Instance:
    id: str                       # "EVRP-002/c101C10"
    dataset_id: Optional[str]
    name: str
    source_format: str
    path: str                     # repo-relative path of the raw file
    sha256: str
    depot: Node
    customers: tuple
    stations: tuple
    vehicle: Vehicle
    has_time_windows: bool
    provenance: dict = field(default_factory=dict)
    extras: dict = field(default_factory=dict)   # source-specific fields, never dropped

    @property
    def n_customers(self) -> int:
        return len(self.customers)

    @property
    def n_stations(self) -> int:
        return len(self.stations)

    def to_dict(self) -> dict:
        return asdict(self)


def dist(a: Node, b: Node) -> float:
    """Euclidean distance (unrounded). Sources that declare rounded EUC_2D are not rounded here."""
    return math.hypot(a.x - b.x, a.y - b.y)
