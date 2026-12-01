"""Tests for the ingestion/access framework: loader, semantic checks, cards, lock, export, CLI."""
import json
import shutil
from pathlib import Path

import pytest

from evrp_bench import (list_instances, load, iter_instances, check_instance, make_lock, verify_lock,
                        check_cards, build_cards, to_cvrp_vrplib, to_json, bibtex_for, InstanceNotFound)
from evrp_bench.model import Instance, Node, Vehicle
from evrp_bench.cli import main as cli

ROOT = Path(__file__).resolve().parents[1]


# ---------- loader -------------------------------------------------------
def test_list_all_local_instances():
    infos = list_instances(root=ROOT)
    assert len(infos) == 109
    assert {i.dataset_id for i in infos} == {"EVRP-001", "EVRP-002"}
    assert len({i.id for i in infos}) == 109


def test_filters():
    tw = list_instances(time_windows=True, root=ROOT)
    assert len(tw) == 92 and all(i.has_time_windows for i in tw)
    assert len(list_instances(time_windows=False, root=ROOT)) == 17
    big = list_instances(dataset="EVRP-002", customers=(100, None), root=ROOT)
    assert big and all(i.customers >= 100 for i in big)
    assert len(list_instances(max_instances=5, root=ROOT)) == 5
    assert all(i.name.startswith("c1") for i in list_instances(name="c1*", root=ROOT))


def test_load_canonical_models_match_parsers():
    a = load("EVRP-001/E-n22-k4", root=ROOT)
    assert a.n_customers == 21 and a.n_stations == 8 and not a.has_time_windows
    assert a.vehicle.battery_capacity == 94 and a.vehicle.load_capacity == 6000 and a.vehicle.fleet_size == 4
    assert a.vehicle.inverse_refueling_rate is None          # missing stays None, never 0
    b = load("EVRP-002/c101C10", root=ROOT)
    assert b.n_customers == 10 and b.has_time_windows and b.vehicle.inverse_refueling_rate == 3.47
    assert b.depot.due is not None and b.provenance["dataset_id"] == "EVRP-002"
    assert len(b.sha256) == 64


def test_load_unknown_instance_suggests():
    with pytest.raises(InstanceNotFound) as e:
        load("EVRP-002/c101", root=ROOT)
    assert "c101" in str(e.value)


def test_iter_instances():
    got = list(iter_instances(dataset="EVRP-001", max_instances=3, root=ROOT))
    assert len(got) == 3 and all(isinstance(g, Instance) for g in got)


# ---------- semantic checks ---------------------------------------------
def _inst(customers, stations=(), Q=10.0, C=10.0, h=1.0, tw=False, speed=1.0, depot=None, fleet=None):
    depot = depot or Node("0", 0, 0, 0, 0.0 if tw else None, 100.0 if tw else None, 0.0 if tw else None)
    return Instance("T/x", "T", "x", "test", "x", "0" * 64, depot, tuple(customers), tuple(stations),
                    Vehicle(Q, C, h, 1.0, speed, fleet), tw)


def codes(inst):
    return {i["code"] for i in check_instance(inst)["issues"]}


def test_corpus_passes_semantic_checks():
    for inst in iter_instances(root=ROOT):
        r = check_instance(inst)
        assert r["status"] == "passed", (inst.id, r["issues"])


def test_demand_exceeds_capacity():
    assert "DEMAND_EXCEEDS_CAPACITY" in codes(_inst([Node("1", 1, 0, 11.0)]))


def test_unreachable_without_station_then_reachable_with_station():
    far = Node("1", 8, 0, 1.0)            # round trip 16 > Q=10
    assert "CUSTOMER_UNREACHABLE" in codes(_inst([far]))
    st = Node("S", 4, 0)                   # depot->S 4 <=10, S->far 4: 2*4 <= 10 from S
    assert "CUSTOMER_UNREACHABLE" not in codes(_inst([far], [st]))


def test_disconnected_station_does_not_help():
    far = Node("1", 30, 0, 1.0)
    isolated = Node("S", 29, 0)            # 29 > Q from depot: not connected
    r = codes(_inst([far], [isolated]))
    assert "CUSTOMER_UNREACHABLE" in r and "STATIONS_DISCONNECTED" in r


def test_time_window_checks():
    inverted = Node("1", 1, 0, 1.0, 50.0, 40.0, 0.0)
    assert "TIME_WINDOW_INVERTED" in codes(_inst([inverted], tw=True))
    too_far = Node("2", 5, 0, 1.0, 0.0, 3.0, 0.0)        # earliest arrival 5 > due 3
    assert "TIME_WINDOW_UNREACHABLE" in codes(_inst([too_far], tw=True))
    late = Node("3", 5, 0, 1.0, 95.0, 99.0, 5.0)         # start 95 + 5 + 5 = 105 > 100
    assert "RETURN_AFTER_DEPOT_CLOSES" in codes(_inst([late], tw=True))
    ok = Node("4", 5, 0, 1.0, 0.0, 50.0, 1.0)
    assert check_instance(_inst([ok], tw=True))["status"] == "passed"


def test_total_demand_vs_fleet_is_warning_not_error():
    r = check_instance(_inst([Node("1", 1, 0, 9.0), Node("2", 1, 1, 9.0)], fleet=1))
    assert r["status"] == "passed" and r["warnings"] == 1


# ---------- cards --------------------------------------------------------
def test_cards_match_registry():
    assert check_cards(ROOT) == []
    cards = build_cards(ROOT)
    assert len(cards) == 15 and cards["EVRP-002"]["parser"] == "schneider_evrptw_tabular"
    assert cards["EVRP-003"]["licence"]["gate"] == "manual_review"


def test_card_drift_is_detected(tmp_path):
    shutil.copytree(ROOT / "data", tmp_path / "data")
    shutil.copytree(ROOT / "acquisition", tmp_path / "acquisition")
    (tmp_path / "data/cards/EVRP-005.json").write_text("{}\n")
    assert any("EVRP-005" in e for e in check_cards(tmp_path))


# ---------- lock ---------------------------------------------------------
def test_committed_lock_verifies():
    lock = json.loads((ROOT / "data/evrp.lock.json").read_text())
    assert len(lock["instances"]) == 109
    assert verify_lock(lock, ROOT) == []


def test_lock_is_deterministic_and_detects_tampering(tmp_path):
    a, b = make_lock(ROOT), make_lock(ROOT)
    assert json.dumps(a) == json.dumps(b)
    shutil.copytree(ROOT / "data", tmp_path / "data")
    f = next((tmp_path / "data/raw/mavrovouniotis-upload").glob("*.evrp"))
    f.write_text(f.read_text() + "\n# tampered\n")
    problems = verify_lock(a, tmp_path)
    assert len(problems) == 1 and "mismatch" in problems[0]


# ---------- export / cite ------------------------------------------------
def test_vrplib_export_is_labelled_relaxation():
    text = to_cvrp_vrplib(load("EVRP-001/E-n22-k4", root=ROOT))
    assert "TYPE : CVRP" in text and "not an EVRP instance" in text
    assert text.count("\n") > 40 and "DIMENSION : 22" in text


def test_json_export_roundtrip():
    d = json.loads(to_json(load("EVRP-002/c101C10", root=ROOT)))
    assert d["id"] == "EVRP-002/c101C10" and len(d["customers"]) == 10


def test_bibtex_contains_dataset_and_paper_doi():
    bib = bibtex_for("EVRP-002/c101C10", ROOT)
    assert "10.17632/h3mrm5dhxw.1" in bib and "10.1287/trsc.2013.0490" in bib


# ---------- CLI ----------------------------------------------------------
def run(capsys, *argv):
    code = cli(["--root", str(ROOT), *argv])
    return code, capsys.readouterr().out


def test_cli_list_and_show(capsys):
    code, out = run(capsys, "list", "--dataset", "EVRP-001", "--max", "2")
    assert code == 0 and "2 instance(s)" in out
    code, out = run(capsys, "show", "EVRP-001/E-n22-k4", "--semantic")
    assert code == 0 and "semantic: passed" in out


def test_cli_validate_and_verify(capsys):
    code, out = run(capsys, "validate", "--semantic")
    assert code == 0 and "109 passed, 0 failed" in out
    code, out = run(capsys, "verify", str(ROOT / "data/evrp.lock.json"))
    assert code == 0 and "109 instances match" in out


def test_cli_pull_respects_licence_gate(capsys):
    code, out = run(capsys, "pull", "EVRP-003")
    assert code == 3 and "manual_review" in out
    code, out = run(capsys, "pull", "EVRP-005")
    assert code == 0 and "dataset-acquisition.yml" in out
    code, out = run(capsys, "pull", "EVRP-002")
    assert code == 0 and "already local" in out


def test_cli_unknown_instance_exit_code(capsys):
    assert cli(["--root", str(ROOT), "show", "EVRP-009/nope"]) == 2
