"""Semantic (necessary-condition) checks for canonical instances.

These checks go beyond parsing. They are NECESSARY conditions only: passing them does
not prove that a feasible solution exists, and never proves optimality.
"""
from __future__ import annotations

from collections import deque
from .model import Instance, dist

EPS = 1e-9


def _issue(level, code, message, **ctx):
    d = {"level": level, "code": code, "message": message}
    d.update(ctx)
    return d


def single_customer_reachability(inst: Instance) -> dict:
    """Exact single-customer test (ignoring load and time).

    Battery resets to Q at the depot and at any charging station. Charging nodes C0 =
    {depot} U stations; edges join charging nodes whose distance can be driven on one
    charge. Customer i is serviceable by some route iff there are charging nodes a, b in
    the depot's connected component with  rate*(d(a,i)+d(i,b)) <= Q.
    Returns {customer_id: bool}.
    """
    v = inst.vehicle
    if v.battery_capacity is None or v.consumption_rate is None:
        return {}
    Q, h = v.battery_capacity, v.consumption_rate
    charge_nodes = [inst.depot, *inst.stations]
    n = len(charge_nodes)
    adj = [[] for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if h * dist(charge_nodes[i], charge_nodes[j]) <= Q + EPS:
                adj[i].append(j)
                adj[j].append(i)
    seen = {0}
    q = deque([0])
    while q:
        u = q.popleft()
        for w in adj[u]:
            if w not in seen:
                seen.add(w)
                q.append(w)
    comp = [charge_nodes[i] for i in sorted(seen)]
    out = {}
    for c in inst.customers:
        d_to = [dist(a, c) for a in comp]
        best = min(d_to) * 2 if d_to else float("inf")
        # best round trip uses nearest entry and nearest exit; the same node is allowed
        out[c.id] = h * best <= Q + EPS
    return out


def station_component_size(inst: Instance) -> int:
    v = inst.vehicle
    if v.battery_capacity is None or v.consumption_rate is None:
        return 0
    nodes = [inst.depot, *inst.stations]
    seen, q = {0}, deque([0])
    while q:
        u = q.popleft()
        for j in range(len(nodes)):
            if j not in seen and v.consumption_rate * dist(nodes[u], nodes[j]) <= v.battery_capacity + EPS:
                seen.add(j)
                q.append(j)
    return len(seen) - 1  # stations connected to the depot


def check_instance(inst: Instance) -> dict:
    """Run all semantic checks. Status is 'failed' if any *error* is found."""
    v = inst.vehicle
    issues = []

    # --- basic sanity
    if v.battery_capacity is not None and v.battery_capacity <= 0:
        issues.append(_issue("error", "NONPOSITIVE_BATTERY", "battery capacity must be positive"))
    if v.load_capacity is not None and v.load_capacity <= 0:
        issues.append(_issue("error", "NONPOSITIVE_LOAD_CAPACITY", "load capacity must be positive"))
    for c in inst.customers:
        if c.demand < 0:
            issues.append(_issue("error", "NEGATIVE_DEMAND", f"customer {c.id} has negative demand", node=c.id))
        if c.service is not None and c.service < 0:
            issues.append(_issue("error", "NEGATIVE_SERVICE_TIME", f"customer {c.id} has negative service time", node=c.id))

    # --- demand vs capacity
    if v.load_capacity is not None:
        for c in inst.customers:
            if c.demand > v.load_capacity + EPS:
                issues.append(_issue("error", "DEMAND_EXCEEDS_CAPACITY",
                                     f"customer {c.id} demand {c.demand} > capacity {v.load_capacity}", node=c.id))
        if v.fleet_size:
            total = sum(c.demand for c in inst.customers)
            if total > v.fleet_size * v.load_capacity + EPS:
                issues.append(_issue("warning", "TOTAL_DEMAND_EXCEEDS_FLEET",
                                     f"total demand {total} > fleet_size*capacity {v.fleet_size * v.load_capacity}"))

    # --- energy reachability (exact for a single customer)
    reach = single_customer_reachability(inst)
    for cid, ok in reach.items():
        if not ok:
            issues.append(_issue("error", "CUSTOMER_UNREACHABLE",
                                 f"customer {cid} cannot be served and left on one charge from any "
                                 "depot-connected charging node", node=cid))
    if inst.stations and v.battery_capacity is not None:
        connected = station_component_size(inst)
        if connected < len(inst.stations):
            issues.append(_issue("warning", "STATIONS_DISCONNECTED",
                                 f"{len(inst.stations) - connected} of {len(inst.stations)} stations are not "
                                 "reachable from the depot via charging nodes"))

    # --- time windows (lower-bound travel time t = d / v)
    if inst.has_time_windows:
        speed = v.speed or 1.0
        dep = inst.depot
        for c in inst.customers:
            if c.ready is None or c.due is None:
                continue
            if c.due < c.ready:
                issues.append(_issue("error", "TIME_WINDOW_INVERTED",
                                     f"customer {c.id}: due {c.due} < ready {c.ready}", node=c.id))
                continue
            t0 = (dep.ready or 0.0) + dist(dep, c) / speed
            if t0 > c.due + EPS:
                issues.append(_issue("error", "TIME_WINDOW_UNREACHABLE",
                                     f"customer {c.id}: earliest arrival {t0:.2f} > due {c.due}", node=c.id))
                continue
            start = max(c.ready, t0)
            back = start + (c.service or 0.0) + dist(c, dep) / speed
            if dep.due is not None and back > dep.due + EPS:
                issues.append(_issue("error", "RETURN_AFTER_DEPOT_CLOSES",
                                     f"customer {c.id}: earliest return {back:.2f} > depot due {dep.due}", node=c.id))

    errors = [i for i in issues if i["level"] == "error"]
    return {"status": "failed" if errors else "passed",
            "errors": len(errors), "warnings": len(issues) - len(errors), "issues": issues,
            "note": "necessary conditions only; not a feasibility or optimality proof"}
