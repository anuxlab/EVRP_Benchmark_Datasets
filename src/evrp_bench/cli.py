"""``evrp`` command line: discover, inspect, validate, lock, cite and export instances.

    evrp list --dataset EVRP-002 --customers 10:100 --time-windows
    evrp show EVRP-002/c101C10 --semantic
    evrp validate --semantic
    evrp lock -o evrp.lock.json  &&  evrp verify evrp.lock.json
    evrp cite EVRP-002/c101C10
    evrp export EVRP-001/E-n22-k4 --format vrplib -o E-n22-k4.vrp
    evrp pull EVRP-004
    evrp cards --check
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .loader import list_instances, load, iter_instances, InstanceNotFound
from .semantic import check_instance
from .lock import make_lock, verify_lock, write_lock
from .cards import load_cards, check_cards, write_cards
from .export import to_json, to_cvrp_vrplib, bibtex_for
from .paths import repo_root
from . import vrprep as vr
from .variants import list_variants, list_by_variant
from . import index as dsindex
from .fetch import fetch as fetch_data, FetchError


def _range(s):
    if s is None:
        return None
    lo, _, hi = s.partition(":")
    if not _:
        lo = hi = lo
    return (int(lo) if lo else None, int(hi) if hi else None)


def _tw(args):
    if args.time_windows:
        return True
    if args.no_time_windows:
        return False
    return None


def _version() -> str:
    try:
        from importlib.metadata import version
        return version("evrp-benchmark-datasets")
    except Exception:  # noqa: BLE001  (running from a checkout)
        v = Path(__file__).resolve().parents[2] / "VERSION"
        return v.read_text().strip() if v.exists() else "unknown"


def cmd_list(a):
    infos = list_instances(dataset=a.dataset.split(",") if a.dataset else None, customers=_range(a.customers),
                           stations=_range(a.stations), time_windows=_tw(a), name=a.name,
                           max_instances=a.max, root=a.root)
    if a.json:
        print(json.dumps([i.__dict__ for i in infos], indent=2))
        return 0
    print(f"{'id':36} {'cust':>5} {'stn':>4} {'TW':>3} {'Q':>8} {'C':>8}")
    for i in infos:
        print(f"{i.id:36} {i.customers:>5} {i.stations:>4} {'y' if i.has_time_windows else '-':>3} "
              f"{i.battery_capacity!s:>8} {i.load_capacity!s:>8}")
    print(f"\n{len(infos)} instance(s)")
    return 0


def cmd_show(a):
    inst = load(a.instance, root=a.root)
    v = inst.vehicle
    print(f"{inst.id}  [{inst.source_format}]\n  file: {inst.path}\n  sha256: {inst.sha256}")
    print(f"  customers={inst.n_customers} stations={inst.n_stations} time_windows={inst.has_time_windows}")
    print(f"  battery Q={v.battery_capacity} load C={v.load_capacity} rate={v.consumption_rate} "
          f"g={v.inverse_refueling_rate} speed={v.speed} fleet={v.fleet_size}")
    if inst.provenance.get("dataset_doi"):
        print(f"  dataset DOI: {inst.provenance['dataset_doi']}  citations: {inst.provenance.get('citation_ids')}")
    if a.semantic:
        r = check_instance(inst)
        print(f"  semantic: {r['status']} ({r['errors']} errors, {r['warnings']} warnings)")
        for i in r["issues"]:
            print(f"    [{i['level']}] {i['code']}: {i['message']}")
    return 0


def cmd_validate(a):
    from .runner import inspect_file
    root = repo_root(a.root)
    failed = warned = n = 0
    report = []
    for info in list_instances(dataset=a.dataset.split(",") if a.dataset else None, root=root):
        n += 1
        inst = load(info.id, root=root)
        row = {"id": info.id, "structural": "passed"}
        if a.semantic:
            r = check_instance(inst)
            row["semantic"] = r["status"]
            row["issues"] = r["issues"]
            failed += r["status"] == "failed"
            warned += r["warnings"] > 0
        report.append(row)
    if a.json:
        print(json.dumps({"instances": n, "failed": failed, "with_warnings": warned, "report": report}, indent=2))
    else:
        level = "structural + semantic" if a.semantic else "structural"
        print(f"validated {n} instance(s) [{level}]: {n - failed} passed, {failed} failed, {warned} with warnings")
        for r in report:
            for i in r.get("issues", []):
                print(f"  {r['id']}: [{i['level']}] {i['code']}: {i['message']}")
    return 1 if failed or (a.fail_on_warning and warned) else 0


def cmd_lock(a):
    if a.output:
        lock = write_lock(a.output, a.root, a.dataset.split(",") if a.dataset else None)
        print(f"wrote {a.output}: {len(lock['instances'])} instances")
    else:
        print(json.dumps(make_lock(a.root, a.dataset.split(",") if a.dataset else None), indent=2))
    return 0


def cmd_verify(a):
    lock = json.loads(Path(a.lockfile).read_text())
    problems = verify_lock(lock, a.root)
    if problems:
        print("\n".join(problems))
        return 1
    print(f"lock verified: {len(lock['instances'])} instances match")
    return 0


def cmd_cite(a):
    print(bibtex_for(a.target, a.root))
    return 0


def cmd_export(a):
    inst = load(a.instance, root=a.root)
    text = to_json(inst) if a.format == "json" else to_cvrp_vrplib(inst)
    if a.output:
        Path(a.output).write_text(text)
        print(f"wrote {a.output}")
    else:
        print(text)
    return 0


def cmd_pull(a):
    """Plan an acquisition: report local state, licence gate and the exact workflow to dispatch."""
    cards = load_cards(a.root)
    card = cards.get(a.dataset)
    if not card:
        print(f"unknown dataset {a.dataset}")
        return 2
    lic, src, loc = card["licence"], card["source"], card["local"]
    local_n = len(list_instances(dataset=a.dataset, root=a.root)) if card.get("parser") else 0
    print(f"{card['id']} - {card['name']}\n  local instances (parser-supported): {local_n}")
    print(f"  source: {src.get('url')}  adapter: {src.get('adapter')}\n  licence: {lic.get('text')} (gate: {lic.get('gate')})")
    if local_n:
        print("  already local - nothing to pull; use `evrp verify` to check integrity.")
        return 0
    if lic.get("gate") == "manual_review" and not a.allow_manual_review:
        print("  REFUSED: licence gate is manual_review. Review the licence evidence "
              f"({lic.get('evidence_url')}) and re-run with --allow-manual-review to plan a staging-only run.")
        return 3
    print("  next step (runs in an ephemeral staging area, never committed directly):")
    print(f"    gh workflow run dataset-acquisition.yml -f dataset={card['id']}")
    print(f"    # or locally: python scripts/acquire_dataset.py --dataset {card['id']} --staging acquisition-staging")
    return 0


def cmd_datasets(a):
    cards = load_cards(a.root)
    print(f"{'id':9} {'licence gate':15} {'local':>6} {'published':>9}  name")
    for did, c in cards.items():
        print(f"{did:9} {str(c['licence'].get('gate')):15} {c['local'].get('instances') or 0:>6} "
              f"{c.get('published_instances') or '-':>9}  {c['name']}")
    return 0


def cmd_cards(a):
    if a.write:
        paths = write_cards(a.root)
        print(f"wrote {len(paths)} cards")
        return 0
    errors = check_cards(a.root)
    print("\n".join(errors) if errors else "cards OK")
    return 1 if errors else 0


def cmd_variants(a):
    rows = list_variants(a.root, local_only=a.local)
    if a.json:
        print(json.dumps(rows, indent=2))
        return 0
    print(f"{'variant':12} {'EVRP ds':>7} {'EVRP loc':>8} {'VRPREP ds':>9} {'VRPREP inst':>11} {'VRPREP loc':>10}  description")
    for r in rows:
        print(f"{r['variant']:12} {r['evrp_datasets']:>7} {r['evrp_local_instances']:>8} {r['vrprep_catalogued_datasets']:>9} "
              f"{r['vrprep_catalogued_instances']:>11} {r['vrprep_local_instances']:>10}  {r['description'] or ''}")
    print(f"\n{len(rows)} variant(s)")
    return 0


def cmd_by_variant(a):
    rows = list_by_variant(a.variant, a.root, pool=a.pool, max_instances=a.max)
    if a.json:
        print(json.dumps(rows, indent=2))
        return 0
    for r in rows:
        print(f"{r['pool']:7} {r['id']:48} size={r['size']!s:>5} TW={'y' if r['time_windows'] else '-'}")
    print(f"\n{len(rows)} local instance(s) of {a.variant.upper()}")
    return 0 if rows else 1


def cmd_vrprep(a):
    root = repo_root(a.root)
    if a.what == "datasets":
        rows = vr.list_vrprep_datasets(variant=a.variant, local_only=a.local, root=root)
        if a.json:
            print(json.dumps(rows, indent=2, default=str))
            return 0
        cat = vr.load_catalogue(root)
        print(f"catalogue origin: {cat.get('origin')}\n")
        for d in rows:
            print(f"{d.get('vrprep_id') or d.get('seed_id'):10} {d['primary_variant']:12} inst={d.get('instances')!s:>5} "
                  f"local={d['local_instances']:>4}  {d['title'][:60]}")
        print(f"\n{len(rows)} dataset(s)")
    elif a.what == "instances":
        rows = vr.list_vrprep_instances(variant=a.variant, dataset=a.dataset, time_windows=True if a.time_windows else None,
                                        valid_only=a.valid_only, max_instances=a.max, root=root)
        if a.json:
            print(json.dumps([r.__dict__ for r in rows], indent=2))
            return 0
        for i in rows:
            print(f"{i.id:52} nodes={i.nodes:>4} req={i.requests:>4} TW={'y' if i.time_windows else '-'} {'ok' if i.valid else 'INVALID'}")
        print(f"\n{len(rows)} instance(s)")
    elif a.what == "validate":
        bad = [i for i in vr.list_vrprep_instances(root=root) if not i.valid]
        for i in bad:
            print(f"INVALID {i.id}")
        print(f"{len(vr.list_vrprep_instances(root=root)) - len(bad)} valid, {len(bad)} invalid")
        return 1 if bad else 0
    elif a.what == "show":
        inst = vr.load_vrprep(a.target, root)
        print(json.dumps({k: v for k, v in inst.to_dict().items() if k not in ("nodes", "requests")} | {"nodes": len(inst.nodes), "requests": len(inst.requests)}, indent=2))
    return 0


def cmd_index(a):
    if a.check:
        problems = dsindex.check_index(a.root, a.repo_url, a.branch)
        for pr in problems:
            print("out of date:", pr)
        print("index is up to date" if not problems else "run: evrp index --write")
        return 1 if problems else 0
    if a.write:
        s = dsindex.write_index(a.root, a.repo_url, a.branch, update_readme=not a.no_readme)
        print(f"wrote data/dataset_index.csv and data/dataset_index.json: {s['datasets']} datasets in {s['rows']} rows, {s['variants']} variants, "
              f"{s['datasets_with_files']} stored here, {s['files']:,} data files")
        return 0
    rows = dsindex.build_index(a.root, a.repo_url, a.branch)
    s = dsindex.stats(rows)
    if a.json:
        print(json.dumps(s))
        return 0
    print(f"{s['datasets']} datasets listed, {s['variants']} problem variants, {s['datasets_with_files']} stored in this repository, "
          f"{s['files']:,} data files (run with --write to update data/dataset_index.csv/.json)")
    return 0


def cmd_fetch(a):
    try:
        r = fetch_data(a.targets, a.variant, a.all, a.base_url, a.dest, a.force)
    except FetchError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(f"{r['datasets']} dataset(s), {r['files']} file(s) ({r['downloaded']} newly downloaded) in {r['destination']}")
    print("Now try:  evrp variants --local   |   evrp list")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="evrp", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"evrp {_version()}")
    ap.add_argument("--root", default=None, help="repository root (default: auto-detect / $EVRP_ROOT)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list", help="list/filter local instances")
    p.add_argument("--dataset"); p.add_argument("--customers", help="MIN:MAX"); p.add_argument("--stations", help="MIN:MAX")
    p.add_argument("--time-windows", action="store_true"); p.add_argument("--no-time-windows", action="store_true")
    p.add_argument("--name", help="glob on file stem, e.g. 'c1*'"); p.add_argument("--max", type=int)
    p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_list)

    p = sub.add_parser("show", help="describe one instance"); p.add_argument("instance")
    p.add_argument("--semantic", action="store_true"); p.set_defaults(fn=cmd_show)

    p = sub.add_parser("validate", help="structural (+ semantic) validation")
    p.add_argument("--dataset"); p.add_argument("--semantic", action="store_true")
    p.add_argument("--fail-on-warning", action="store_true"); p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_validate)

    p = sub.add_parser("lock", help="write/print a corpus lockfile"); p.add_argument("-o", "--output")
    p.add_argument("--dataset"); p.set_defaults(fn=cmd_lock)
    p = sub.add_parser("verify", help="verify a lockfile against local files"); p.add_argument("lockfile")
    p.set_defaults(fn=cmd_verify)

    p = sub.add_parser("cite", help="BibTeX for a dataset or instance"); p.add_argument("target"); p.set_defaults(fn=cmd_cite)
    p = sub.add_parser("export", help="export an instance"); p.add_argument("instance")
    p.add_argument("--format", choices=["json", "vrplib"], default="json"); p.add_argument("-o", "--output")
    p.set_defaults(fn=cmd_export)

    p = sub.add_parser("pull", help="plan acquisition of a dataset (licence-gated)"); p.add_argument("dataset")
    p.add_argument("--allow-manual-review", action="store_true"); p.set_defaults(fn=cmd_pull)
    p = sub.add_parser("datasets", help="list dataset cards"); p.set_defaults(fn=cmd_datasets)
    p = sub.add_parser("cards", help="check or regenerate dataset cards"); p.add_argument("--write", action="store_true")
    p.add_argument("--check", action="store_true"); p.set_defaults(fn=cmd_cards)
    p = sub.add_parser("variants", help="problem variants across all local pools"); p.add_argument("--local", action="store_true")
    p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_variants)
    p = sub.add_parser("by-variant", help="list local instances of a problem variant (any pool)"); p.add_argument("variant")
    p.add_argument("--pool", choices=["evrp", "vrprep"]); p.add_argument("--max", type=int); p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_by_variant)
    p = sub.add_parser("vrprep", help="VRP-REP pool: datasets, instances, inventory, validate, show, cite")
    p.add_argument("what", choices=["datasets", "instances", "validate", "show"])
    p.add_argument("target", nargs="?"); p.add_argument("--variant"); p.add_argument("--dataset"); p.add_argument("--local", action="store_true")
    p.add_argument("--time-windows", action="store_true"); p.add_argument("--valid-only", action="store_true")
    p.add_argument("--max", type=int); p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_vrprep)
    p = sub.add_parser("index", help="build / refresh the main dataset index (data/dataset_index.csv and .json)")
    p.add_argument("--write", action="store_true"); p.add_argument("--no-readme", action="store_true", help="do not refresh the numbers in README.md")
    p.add_argument("--repo-url", default=dsindex.REPO_URL); p.add_argument("--branch", default=dsindex.BRANCH)
    p.add_argument("--check", action="store_true", help="exit 1 when the index, README badges or data/raw/README.md are out of date")
    p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_index)
    p = sub.add_parser("fetch", help="download datasets from GitHub into the local data folder (pip installs)")
    p.add_argument("targets", nargs="*", help="dataset ids, e.g. EVRP-002 or 2014-0001")
    p.add_argument("--variant"); p.add_argument("--all", action="store_true"); p.add_argument("--force", action="store_true")
    p.add_argument("--base-url"); p.add_argument("--dest", help="default: the evrp data cache folder ($EVRP_DATA_HOME)")
    p.set_defaults(fn=cmd_fetch)

    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except InstanceNotFound as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
