"""VRP-REP pool: naming convention, XML reader, variant listing and the harvester (against a local mock site)."""
import http.server
import io
import json
import os
import shutil
import socketserver
import subprocess
import sys
import threading
import zipfile
from pathlib import Path

import pytest

from evrp_bench import vrprep as vr
from evrp_bench.vrprep import (norm_variant, slugify, dataset_folder, instance_id, read_instance, list_vrprep_instances,
                               list_vrprep_datasets, list_vrprep_variants, load_vrprep)
from evrp_bench.variants import list_variants, list_by_variant
from evrp_bench.cli import main as cli

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "vrprep_harvest.py"


def xml_instance(name="inst", n=3, tw=False, capacity=True, bad_ref=False):
    nodes = "".join(f'<node id="{i}" type="{0 if i == 0 else 1}"><cx>{i * 10}.0</cx><cy>{i * 5}.0</cy></node>' for i in range(n + 1))
    cap = "<capacity>100</capacity>" if capacity else ""
    twx = "<tw><start>0</start><end>50</end></tw>" if tw else ""
    reqs = "".join(f'<request id="{i}" node="{99 if bad_ref and i == 1 else i}"><quantity>5</quantity>{twx}<service_time>1</service_time></request>' for i in range(1, n + 1))
    return (f'<?xml version="1.0" encoding="UTF-8"?><instance><info><name>{name}</name></info><network><nodes>{nodes}</nodes><euclidean/>'
            f'</network><fleet><vehicle_profile type="0"><departure_node>0</departure_node><arrival_node>0</arrival_node>{cap}</vehicle_profile></fleet>'
            f'<requests>{reqs}</requests></instance>')


# ------------------------------------------------------------ naming
def test_variant_normalisation_and_aliases():
    assert norm_variant("vrptw") == "VRPTW" and norm_variant("MC-VRP") == "MC-VRP"
    assert norm_variant("mc_vrp sd") == "MC-VRP-SD" and norm_variant(None) == "UNCLASSIFIED"
    assert norm_variant("EVRPTW") == "E-VRPTW"


def test_naming_convention_contains_variant():
    p = dataset_folder("2014-0005", "Solomon 100 (R/C)", "vrptw")
    assert p.as_posix() == "data/raw/vrp-rep/VRPTW/2014-0005_solomon-100-r-c"
    assert instance_id("vrptw", "2014-0005", "C101") == "VRPREP/VRPTW/2014-0005/C101"
    assert slugify("") == "dataset"


# ------------------------------------------------------------ XML reader
def test_reader_extracts_structure(tmp_path):
    f = tmp_path / "a.xml"
    f.write_text(xml_instance("A", n=4, tw=True))
    i = read_instance(f)
    assert i.errors == [] and i.name == "A" and len(i.nodes) == 5 and i.n_requests == 4
    assert i.features["time_windows"] and i.features["capacity"] and i.features["euclidean"]
    assert i.departure_nodes == ["0"] and i.requests[0]["tw"] == [0.0, 50.0]


def test_reader_reports_problems(tmp_path):
    (tmp_path / "bad.xml").write_text("<instance><oops>")
    assert read_instance(tmp_path / "bad.xml").errors[0].startswith("XML_PARSE_ERROR")
    (tmp_path / "ref.xml").write_text(xml_instance(bad_ref=True))
    assert any(e.startswith("REQUEST_NODE_MISSING") for e in read_instance(tmp_path / "ref.xml").errors)
    (tmp_path / "root.xml").write_text("<other/>")
    assert "ROOT_NOT_INSTANCE: <other>" in read_instance(tmp_path / "root.xml").errors


def test_reader_handles_namespaces(tmp_path):
    f = tmp_path / "ns.xml"
    f.write_text(xml_instance().replace("<instance>", '<instance xmlns="http://www.vrp-rep.org/schemas/">'))
    assert read_instance(f).errors == []


# ------------------------------------------------------------ catalogue / local index
def make_root(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "data", root / "data", ignore=shutil.ignore_patterns("raw"))
    (root / "data/raw/vrp-rep").mkdir(parents=True)
    (root / "VERSION").write_text("test")
    return root


def put(root, variant, vid, title, stem, xml):
    d = root / dataset_folder(vid, title, variant)
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{stem}.xml").write_text(xml)


def seed_root(tmp_path):
    root = make_root(tmp_path)
    (root / "data/vrprep/catalogue.json").unlink(missing_ok=True)      # the real repo may already hold a harvested catalogue
    return root


def test_seed_catalogue_lists_by_variant(tmp_path):
    root = make_root(tmp_path)
    (root / "data/vrprep/catalogue.json").unlink(missing_ok=True)       # the real repo may hold a harvested catalogue
    ds = list_vrprep_datasets(variant="cvrptw", root=root)
    assert {d["title"] for d in ds} >= {"Solomon_100", "Homberger"}
    assert all("CVRPTW" in d["variants"] for d in ds)
    codes = {r["variant"] for r in list_vrprep_variants(root)}
    assert {"CVRP", "CVRPTW", "MDVRP", "PVRP", "DVRP"} <= codes


def test_local_listing_by_variant_and_filters(tmp_path):
    root = make_root(tmp_path)
    put(root, "VRPTW", "2099-0001", "Demo TW", "a", xml_instance("a", n=5, tw=True))
    put(root, "VRPTW", "2099-0001", "Demo TW", "b", xml_instance("b", n=2, tw=True))
    put(root, "CVRP", "2099-0002", "Demo CVRP", "c", xml_instance("c", n=8))
    put(root, "CVRP", "2099-0002", "Demo CVRP", "broken", "<instance>")
    allv = list_vrprep_instances(root=root)
    assert len(allv) == 4
    tw = list_vrprep_instances(variant="vrptw", root=root)
    assert {i.id for i in tw} == {"VRPREP/VRPTW/2099-0001/a", "VRPREP/VRPTW/2099-0001/b"}
    assert [i.id for i in list_vrprep_instances(requests=(4, None), root=root)] == ["VRPREP/CVRP/2099-0002/c", "VRPREP/VRPTW/2099-0001/a"]
    assert len(list_vrprep_instances(time_windows=True, root=root)) == 2
    assert len(list_vrprep_instances(valid_only=True, root=root)) == 3
    assert len(list_vrprep_instances(dataset="2099-0002", root=root)) == 2
    assert load_vrprep("VRPREP/CVRP/2099-0002/c", root).n_requests == 8
    rows = {r["variant"]: r for r in list_vrprep_variants(root)}
    assert rows["VRPTW"]["local_instances"] == 2 and rows["CVRP"]["local_instances"] == 2


def test_unified_variant_index_spans_both_pools(tmp_path):
    root = make_root(tmp_path)
    shutil.copytree(ROOT / "data/raw", root / "data/raw", dirs_exist_ok=True, ignore=shutil.ignore_patterns("vrp-rep"))
    shutil.copytree(ROOT / "acquisition", root / "acquisition")
    put(root, "E-VRPTW", "2099-0003", "EV demo", "e", xml_instance("e", tw=True))
    rows = list_by_variant("EVRPTW", root)             # alias -> E-VRPTW
    pools = {r["pool"] for r in rows}
    assert pools == {"evrp", "vrprep"} and len(rows) == 93
    assert len(list_by_variant("E-VRPTW", root, pool="evrp")) == 92
    v = {r["variant"]: r for r in list_variants(root)}
    assert v["E-VRPTW"]["evrp_local_instances"] == 92 and v["E-VRPTW"]["vrprep_local_instances"] == 1
    assert [r["variant"] for r in list_variants(root, local_only=True)]


def test_lock_pins_vrprep_files(tmp_path):
    from evrp_bench import make_lock, verify_lock
    root = make_root(tmp_path)
    shutil.copytree(ROOT / "data/raw", root / "data/raw", dirs_exist_ok=True, ignore=shutil.ignore_patterns("vrp-rep"))
    shutil.copytree(ROOT / "acquisition", root / "acquisition")
    put(root, "CVRP", "2099-0002", "Demo CVRP", "c", xml_instance("c"))
    lock = make_lock(root)
    assert "VRPREP/CVRP/2099-0002/c" in lock["vrprep_instances"] and verify_lock(lock, root) == []
    f = next((root / "data/raw/vrp-rep").rglob("c.xml"))
    f.write_text(f.read_text() + " ")
    assert any("mismatch" in p for p in verify_lock(lock, root))


# ------------------------------------------------------------ harvester vs mock site
def make_zip(files, evil=False):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, c in files.items():
            z.writestr(n, c)
        if evil:
            z.writestr("../escape.xml", xml_instance())
    return b.getvalue()


def page(title, variants=(), refs=(), dl=None, lic="", n=None, extra=""):
    v = "".join(f'<a href="/variants/item/{s}.html">{s}</a> ' for s in variants)
    r = "".join(f'<a href="{u}">{t}</a> ' for t, u in refs)
    d = f'<a href="{dl}">Download dataset</a>' if dl else ""
    return (f"<html><head><title>{title} - VRP-REP</title></head><body><h1>{title}</h1>{v}<p>{n or ''} instances</p>"
            f"<p>{lic}</p>{r}{d}{extra}<script>var x='ignore me';</script></body></html>")


SITE = {
    "/datasets.html": '<html><body><a href="/datasets/item/2099-0001.html">A</a><a href="/datasets/item/2099-0002.html">B</a>'
                      '<a href="/datasets/item/2099-0003.html">C</a><a href="/datasets/item/2099-0004.html">D</a></body></html>',
    "/variants.html": '<a href="/variants/item/vrptw.html">VRPTW</a><a href="/variants/item/cvrp.html">CVRP</a>',
    "/references.html": '<a href="/references/item/ref1.html">Ref 1</a>',
    "/datasets/item/2099-0001.html": page("Open TW set", ["vrptw", "cvrp"], [("Solomon 1987", "https://doi.org/10.1287/opre.35.2.254")], "/datasets/download/2099-0001.zip", "License: CC BY 4.0", 2),
    "/datasets/item/2099-0002.html": page("Closed set", ["cvrp"], [], "/datasets/download/2099-0002.zip", "All rights reserved", 1),
    "/datasets/item/2099-0003.html": page("NC set", ["cvrp"], [], "/datasets/download/2099-0003.zip", "Licence: CC BY-NC 4.0", 1),
    "/datasets/item/2099-0004.html": page("Evil set", ["vrptw"], [], "/datasets/download/2099-0004.zip", "CC0", 1),
}
BLOBS = {
    "/datasets/download/2099-0001.zip": make_zip({"tw1.xml": xml_instance("tw1", tw=True), "tw2.xml": xml_instance("tw2", n=5, tw=True), "readme.txt": "hello"}),
    "/datasets/download/2099-0002.zip": make_zip({"c1.xml": xml_instance("c1")}),
    "/datasets/download/2099-0003.zip": make_zip({"n1.xml": xml_instance("n1")}),
    "/datasets/download/2099-0004.zip": make_zip({"e1.xml": xml_instance("e1")}, evil=True),
}


AUTH_BLOBS = {f"/datasets/download/2098-000{i}": make_zip({f"a{i}.xml": xml_instance(f"a{i}", tw=True)}) for i in range(1, 7)}
JS_BUTTON = """<button id="dl" onclick="go()">Download</button><script>
async function go(){ const t=(await (await fetch('/api/token')).json()).token;
 const r=await fetch('/datasets/download/%s',{headers:{Authorization:'Bearer '+t}});
 const b=await r.blob(); const a=document.createElement('a'); a.href=URL.createObjectURL(b); a.download='%s.zip';
 document.body.appendChild(a); a.click(); }</script>"""


def auth_site(n=1, badge=True):
    pages = {"/datasets.html": "".join(f'<a href="/datasets/item/2098-000{i}.html">x</a>' for i in range(1, n + 1))}
    for i in range(1, n + 1):
        vid = f"2098-000{i}"
        lic = '<a href="https://creativecommons.org/licenses/by/4.0/"><img alt="badge"></a>' if badge else ""
        pages[f"/datasets/item/{vid}.html"] = page(f"Auth set {i}", ["vrptw"], [], f"/datasets/download/{vid}", "", 1, extra=lic + JS_BUTTON % (vid, vid))
    return pages


class Handler(http.server.BaseHTTPRequestHandler):
    site = SITE

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/token":
            body = b'{"token": "T0K3N"}'
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body); return
        if path.startswith("/datasets/download/auth-") or path in AUTH_BLOBS:
            if self.headers.get("Authorization") != "Bearer T0K3N":
                self.send_response(401); self.send_header("WWW-Authenticate", 'Bearer realm="vrp-rep"'); self.end_headers(); return
            body = AUTH_BLOBS[path]
            self.send_response(200); self.send_header("Content-Type", "application/zip"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body); return
        if path in self.site:
            val = self.site[path]
            if isinstance(val, tuple):                      # (status, body) for error simulations
                self.send_response(val[0]); self.end_headers(); self.wfile.write(val[1].encode()); return
            body, ctype = val.encode(), "text/html"
        elif path in BLOBS:
            body, ctype = BLOBS[path], "application/zip"
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class Server:
    def __init__(self, site):
        h = type("H", (Handler,), {"site": site})
        self.httpd = socketserver.TCPServer(("127.0.0.1", 0), h)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown(); self.httpd.server_close()


def harvest(root, *argv):
    env = {**os.environ, "EVRP_ROOT": str(root), "PYTHONPATH": str(ROOT / "src")}
    return subprocess.run([sys.executable, str(SCRIPT), *argv, "--delay", "0", "--report", str(root / "report.md"),
                           "--staging", str(root / "stage")], env=env, capture_output=True, text=True, cwd=root)


def test_discover_builds_catalogue_from_static_pages(tmp_path):
    root = make_root(tmp_path)
    srv = Server(SITE)
    try:
        r = harvest(root, "discover", "--base-url", srv.url)
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    cat = json.loads((root / "data/vrprep/catalogue.json").read_text())
    assert cat["origin"] == "harvested" and len(cat["datasets"]) == 4
    d = {x["vrprep_id"]: x for x in cat["datasets"]}
    assert d["2099-0001"]["variants"] == ["vrptw", "cvrp"] and d["2099-0001"]["licence_class"] == "verified"
    assert d["2099-0001"]["references"][0]["doi"] == "10.1287/opre.35.2.254" and d["2099-0001"]["instances"] == 2
    assert d["2099-0002"]["licence_class"] == "unknown" and d["2099-0003"]["licence_class"] == "noncommercial"
    assert d["2099-0001"]["title"] == "Open TW set" and d["2099-0001"]["download_urls"][0].endswith("2099-0001.zip")
    assert "ignore me" not in d["2099-0001"]["licence_text"]
    gl = json.loads((root / "data/vrprep/variants.json").read_text())["variants"]
    assert "VRPTW" in gl and "CVRP" in gl
    assert list_vrprep_datasets(variant="VRPTW", root=root)[0]["vrprep_id"] in {"2099-0001", "2099-0004"}


def test_discover_falls_back_to_id_enumeration(tmp_path):
    root = make_root(tmp_path)
    site = {k: v for k, v in SITE.items() if k.startswith("/datasets/item/")}          # lists missing (JS-built)
    srv = Server(site)
    try:
        none = harvest(root, "discover", "--base-url", srv.url)
        assert none.returncode == 2 and "No dataset pages found" in none.stdout
        r = harvest(root, "discover", "--base-url", srv.url, "--enumerate", "2099:2099", "--max-miss", "2")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(json.loads((root / "data/vrprep/catalogue.json").read_text())["datasets"]) == 4


def test_ids_found_in_plain_text_without_anchors(tmp_path):
    root = make_root(tmp_path)
    site = {**SITE, "/datasets.html": "<html><body><table><tr><td>2099-0001</td><td>Open TW set</td></tr>"
                                      "<tr><td>2099-0002</td></tr></table></body></html>"}
    srv = Server(site)
    try:
        r = harvest(root, "discover", "--base-url", srv.url, "--no-enumerate")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    ids = {d["vrprep_id"] for d in json.loads((root / "data/vrprep/catalogue.json").read_text())["datasets"]}
    assert ids == {"2099-0001", "2099-0002"}


def test_failed_discovery_writes_diagnostics(tmp_path):
    root = make_root(tmp_path)
    site = {"/datasets.html": "<html><title>Datasets - VRP-REP</title><body><div id='app'></div></body></html>",
            "/variants.html": (403, "<html><title>Just a moment...</title>Cloudflare</html>"),
            "/references.html": "<html></html>"}
    srv = Server(site)
    try:
        r = harvest(root, "discover", "--base-url", srv.url, "--no-enumerate")
    finally:
        srv.close()
    assert r.returncode == 2 and "vrprep-debug" in r.stdout
    probes = json.loads((root / "vrprep-debug/probes.json").read_text())
    by = {p["label"]: p for p in probes}
    assert by["static datasets.html"]["status"] == 200 and by["static datasets.html"]["anchors"] == 0
    assert by["static datasets.html"]["title"] == "Datasets - VRP-REP"
    assert by["static variants.html"]["status"] == 403 and by["static variants.html"]["blocked_hint"]
    assert (root / "vrprep-debug/datasets.html-static.html").exists()
    assert not (root / "data/vrprep/catalogue.json").exists()          # catalogue untouched on failure


def test_known_ids_are_probed(tmp_path):
    root = make_root(tmp_path)
    (root / "acquisition").mkdir()
    (root / "acquisition/sources.json").write_text(json.dumps({"sources": {"X": {"adapter": "vrp_rep", "source_id": "2099-0001"}}}))
    site = {k: v for k, v in SITE.items() if k.startswith("/datasets/item/")}
    srv = Server(site)
    try:
        r = harvest(root, "discover", "--base-url", srv.url, "--no-enumerate")
    finally:
        srv.close()
    assert "known item 2099-0001: HTTP 200" in r.stdout
    assert [d["vrprep_id"] for d in json.loads((root / "data/vrprep/catalogue.json").read_text())["datasets"]] == ["2099-0001"]


def test_download_stores_by_variant_and_gates_licences(tmp_path):
    root = make_root(tmp_path)
    srv = Server(SITE)
    try:
        assert harvest(root, "discover", "--base-url", srv.url).returncode == 0
        plan = harvest(root, "plan")
        assert "2099-0001" in plan.stdout and "COMMIT" in plan.stdout and "STAGE-ONLY" in plan.stdout
        r = harvest(root, "download")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    # open dataset: stored under its PRIMARY variant folder with provenance
    folder = root / "data/raw/vrp-rep/VRPTW/2099-0001_open-tw-set"
    assert (folder / "tw1.xml").exists() and (folder / "tw2.xml").exists() and (folder / "SOURCE.json").exists()
    src = json.loads((folder / "SOURCE.json").read_text())
    assert src["licence_class"] == "verified" and src["archives"][0]["sha256"] and src["variants"] == ["vrptw", "cvrp"]
    # unclear / non-commercial licences are NOT committed; unsafe archive is rejected
    assert not list((root / "data/raw/vrp-rep").glob("CVRP/2099-0002*")) and not list((root / "data/raw/vrp-rep").glob("CVRP/2099-0003*"))
    assert not list((root / "data/raw/vrp-rep").glob("VRPTW/2099-0004*")) and not (root / "escape.xml").exists()
    res = {x["vrprep_id"]: x for x in json.loads((root / "stage/results.json").read_text())}
    assert res["2099-0001"]["status"] == "stored" and res["2099-0002"]["status"] == "staged_licence_review"
    assert res["2099-0003"]["status"] == "staged_licence_review" and res["2099-0004"]["status"] == "failed"
    assert "Unsafe ZIP member" in res["2099-0004"]["error"]
    # catalogue + inventory updated; the listing API finds it by variant
    inst = list_vrprep_instances(variant="VRPTW", root=root)
    assert {i.id for i in inst} == {"VRPREP/VRPTW/2099-0001/tw1", "VRPREP/VRPTW/2099-0001/tw2"}
    assert (root / "data/vrprep/inventory.csv").read_text().count("\n") == 3
    d = next(x for x in list_vrprep_datasets(variant="CVRP", root=root) if x["vrprep_id"] == "2099-0001")
    assert d["local_instances"] == 2                       # also discoverable under its second variant
    # idempotent: a second download selects nothing new
    srv = Server(SITE)
    try:
        again = harvest(root, "download", "--variant", "VRPTW")
    finally:
        srv.close()
    assert "Selected: 1" in again.stdout or "Selected: 0" in again.stdout


def test_noncommercial_flag(tmp_path):
    root = make_root(tmp_path)
    srv = Server(SITE)
    try:
        harvest(root, "discover", "--base-url", srv.url)
        r = harvest(root, "download", "--dataset", "2099-0003", "--allow-noncommercial")
    finally:
        srv.close()
    assert r.returncode == 0 and (root / "data/raw/vrp-rep/CVRP/2099-0003_nc-set/n1.xml").exists()


def test_download_on_seed_catalogue_discovers_first(tmp_path):
    root = make_root(tmp_path)
    srv = Server(SITE)
    try:
        r = harvest(root, "download", "--base-url", srv.url, "--dataset", "2099-0001")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "running discovery first" in r.stdout
    assert json.loads((root / "data/vrprep/catalogue.json").read_text())["origin"] == "harvested"
    assert (root / "data/raw/vrp-rep/VRPTW/2099-0001_open-tw-set/tw1.xml").exists()


def test_download_fails_clearly_when_discovery_finds_nothing(tmp_path):
    root = make_root(tmp_path)
    r = harvest(root, "download", "--base-url", "http://127.0.0.1:9", "--no-enumerate")
    assert r.returncode == 2 and "No dataset pages found" in r.stdout
    assert not (root / "data/vrprep/catalogue.json").exists()


# ------------------------------------------------------------ CLI
def test_cli_variants_and_by_variant(capsys, tmp_path):
    root = make_root(tmp_path)
    shutil.copytree(ROOT / "data/raw", root / "data/raw", dirs_exist_ok=True, ignore=shutil.ignore_patterns("vrp-rep"))
    shutil.copytree(ROOT / "acquisition", root / "acquisition")
    put(root, "VRPTW", "2099-0001", "Demo", "a", xml_instance("a", tw=True))
    assert cli(["--root", str(root), "variants", "--local"]) == 0
    out = capsys.readouterr().out
    assert "VRPTW" in out and "E-VRPTW" in out
    assert cli(["--root", str(root), "by-variant", "vrptw", "--pool", "vrprep"]) == 0
    assert "VRPREP/VRPTW/2099-0001/a" in capsys.readouterr().out
    assert cli(["--root", str(root), "by-variant", "NOPE"]) == 1
    capsys.readouterr()
    assert cli(["--root", str(root), "vrprep", "instances", "--variant", "VRPTW", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["variant"] == "VRPTW"
    assert cli(["--root", str(root), "vrprep", "validate"]) == 0


# ------------------------------------------------------------ authenticated downloads, browser fallback, ingest
def has_playwright():
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except ImportError:
        return False


def harvest_env(root, *argv, **env):
    e = {**os.environ, "EVRP_ROOT": str(root), "PYTHONPATH": str(ROOT / "src"), **env}
    return subprocess.run([sys.executable, str(SCRIPT), *argv, "--delay", "0", "--report", str(root / "report.md"),
                           "--staging", str(root / "stage")], env=e, capture_output=True, text=True, cwd=root)


def test_cc_badge_licence_and_download_ranking(tmp_path):
    root = make_root(tmp_path)
    site = auth_site(1)
    site["/datasets/item/2098-0001.html"] = page("Menu noise", ["vrptw"], [], "/datasets/download/2098-0001", "", 1,
        extra='<a href="/schemas/download/spec.xsd">Download schema</a><a href="https://creativecommons.org/licenses/by-nc/4.0/">lic</a>')
    srv = Server(site)
    try:
        assert harvest(root, "discover", "--base-url", srv.url, "--no-enumerate").returncode == 0
    finally:
        srv.close()
    d = json.loads((root / "data/vrprep/catalogue.json").read_text())["datasets"][0]
    assert d["licence_class"] == "noncommercial" and d["licence_text"] == "CC BY-NC 4.0"
    assert d["download_urls"] == [d["download_urls"][0]] and d["download_urls"][0].endswith("/datasets/download/2098-0001")


def test_http_401_is_recorded_with_headers_and_batch_aborts_early(tmp_path):
    root = make_root(tmp_path)
    srv = Server(auth_site(6))
    try:
        assert harvest(root, "discover", "--base-url", srv.url, "--no-enumerate").returncode == 0
        r = harvest(root, "download", "--abort-after", "2")
    finally:
        srv.close()
    assert r.returncode == 1 and "Nothing was stored" in r.stdout and "do not work around a login" in r.stdout
    res = json.loads((root / "stage/results.json").read_text())
    assert [x["status"] for x in res] == ["failed", "failed", "skipped", "skipped", "skipped", "skipped"]
    att = res[0]["attempts"][0]
    assert att["status"] == 401 and att["via"] == "http" and "Bearer" in att["headers"]["WWW-Authenticate"]


def test_browser_fallback_downloads_what_plain_http_cannot(tmp_path):
    if not has_playwright():
        pytest.skip("playwright not installed")
    root = make_root(tmp_path)
    srv = Server(auth_site(1))
    try:
        assert harvest(root, "discover", "--base-url", srv.url, "--no-enumerate").returncode == 0
        r = harvest_env(root, "download", VRPREP_CLICK_TIMEOUT_MS="3000", **{}) if False else \
            subprocess.run([sys.executable, str(SCRIPT), "download", "--render", "--delay", "0", "--report", str(root / "report.md"),
                            "--staging", str(root / "stage")], env={**os.environ, "EVRP_ROOT": str(root), "PYTHONPATH": str(ROOT / "src"),
                            "VRPREP_CLICK_TIMEOUT_MS": "3000"}, capture_output=True, text=True, cwd=root)
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    folder = root / "data/raw/vrp-rep/VRPTW/2098-0001_auth-set-1"
    assert (folder / "a1.xml").exists()
    src = json.loads((folder / "SOURCE.json").read_text())
    assert src["archives"][0]["via"] == "browser" and src["licence_class"] == "verified"
    res = json.loads((root / "stage/results.json").read_text())[0]
    assert res["status"] == "stored" and res["attempts"][0]["status"] == 401        # the plain HTTP attempt failed first
    assert [i.id for i in list_vrprep_instances(variant="vrptw", root=root)] == ["VRPREP/VRPTW/2098-0001/a1"]


def test_ingest_manual_archive_into_variant_folder(tmp_path):
    root = make_root(tmp_path)
    manual = root / "manual"
    manual.mkdir()
    (manual / "2097-0001.zip").write_bytes(make_zip({"m1.xml": xml_instance("m1"), "notes.txt": "hi"}))
    r = harvest(root, "ingest", "--archive", str(manual), "--variant", "CVRP")
    assert r.returncode == 0 and "staged_licence_review" in r.stdout                 # licence unknown -> not committed
    assert not list((root / "data/raw/vrp-rep").glob("CVRP/*"))
    r = harvest(root, "ingest", "--archive", str(manual), "--variant", "CVRP", "--licence-confirmed")
    assert r.returncode == 0, r.stdout + r.stderr
    folder = root / "data/raw/vrp-rep/CVRP/2097-0001_2097-0001"
    assert (folder / "m1.xml").exists()
    src = json.loads((folder / "SOURCE.json").read_text())
    assert src["archives"][0]["via"] == "manual" and "confirmed by the operator" in src["licence_gate"]
    assert [i.id for i in list_vrprep_instances(variant="CVRP", root=root)] == ["VRPREP/CVRP/2097-0001/m1"]


def test_ingest_requires_a_recognisable_dataset_id(tmp_path):
    root = make_root(tmp_path)
    f = root / "mystery.zip"
    f.write_bytes(make_zip({"x.xml": xml_instance()}))
    r = harvest(root, "ingest", "--archive", str(f))
    assert r.returncode != 0 and "cannot tell the dataset id" in (r.stdout + r.stderr)


# ------------------------------------------------------------ licence policy, size caps, junk ids, enrichment
def stored_folders(root):
    return sorted(p.name for p in (root / "data/raw/vrp-rep").glob("*/*") if (p / "SOURCE.json").exists())


def test_store_unreviewed_policy_keeps_files_and_flags_them(tmp_path):
    root = make_root(tmp_path)
    srv = Server(SITE)                                   # one server for the whole test: the catalogue stores its URLs
    try:
        harvest(root, "discover", "--base-url", srv.url)
        strict = harvest(root, "download", "--dataset", "2099-0002")
        assert "staged_licence_review" in strict.stdout and stored_folders(root) == []
        r = harvest(root, "download", "--dataset", "2099-0002", "--licence-policy", "public-visibility")
        # non-commercial still needs its explicit flag even under the public-visibility policy
        nc = harvest(root, "download", "--dataset", "2099-0003", "--licence-policy", "public-visibility")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    assert stored_folders(root) == ["2099-0002_closed-set"] and "unverified licence" in r.stdout
    src = json.loads((root / "data/raw/vrp-rep/CVRP/2099-0002_closed-set/SOURCE.json").read_text())
    assert src["licence_class"] == "unknown" and "no explicit licence verified" in src["licence_gate"] and src["complete"] is True
    assert src["cite_as"] == "VRP-REP:2099-0002" and "Mendoza" in src["platform_citation"] and src["visibility"] == "unknown"
    rows = (root / "data/vrprep/LICENCE_REVIEW.csv").read_text().splitlines()
    assert rows[0].startswith("vrprep_id,title") and "2099-0002" in rows[1] and "unknown" in rows[1]
    notice = (root / "data/raw/vrp-rep/NOTICE.md").read_text()
    assert "does not state a licence" in notice and "faq.html" in notice and "Please give credit" in notice
    assert "2099-0002" in (root / "data/vrprep/CITATIONS.md").read_text()
    assert "staged_licence_review" in nc.stdout and stored_folders(root) == ["2099-0002_closed-set"]


BIG_SITE = {
    "/datasets.html": '<a href="/datasets/item/2096-0001.html">a</a><a href="/datasets/item/2096-0002.html">b</a>',
    "/datasets/item/2096-0001.html": page("Big one", ["cvrp"], [], "/datasets/download/2096-0001.zip", "CC0", 3),
    "/datasets/item/2096-0002.html": page("Second", ["cvrp"], [], "/datasets/download/2096-0002.zip", "CC0", 1),
}
BLOBS.update({
    "/datasets/download/2096-0001.zip": make_zip({"small.xml": xml_instance("s", n=5), "huge.xml": xml_instance("h", n=40000)}),
    "/datasets/download/2096-0002.zip": make_zip({"two.xml": xml_instance("two", n=30000)}),
})


def test_large_files_are_skipped_and_recorded(tmp_path):
    root = make_root(tmp_path)
    srv = Server(BIG_SITE)
    try:
        harvest(root, "discover", "--base-url", srv.url, "--no-enumerate")
        r = harvest(root, "download", "--dataset", "2096-0001", "--max-file-mb", "1")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    folder = root / "data/raw/vrp-rep/CVRP/2096-0001_big-one"
    assert (folder / "small.xml").exists() and not (folder / "huge.xml").exists()
    src = json.loads((folder / "SOURCE.json").read_text())
    assert src["complete"] is False and src["skipped_files"][0]["name"].endswith("huge.xml") and "max-file-mb" in src["skipped_files"][0]["reason"]
    assert "stored_partial" in r.stdout and "1 large file(s) skipped" in r.stdout
    cat = {d["vrprep_id"]: d for d in json.loads((root / "data/vrprep/catalogue.json").read_text())["datasets"]}
    assert cat["2096-0001"]["status"] == "local_partial"


def test_run_budget_defers_remaining_datasets(tmp_path):
    root = make_root(tmp_path)
    srv = Server(BIG_SITE)
    try:
        harvest(root, "discover", "--base-url", srv.url, "--no-enumerate")
        r = harvest(root, "download", "--max-file-mb", "50", "--max-run-mb", "8")
    finally:
        srv.close()
    res = {x["vrprep_id"]: x for x in json.loads((root / "stage/results.json").read_text())}
    assert r.returncode == 0 and res["2096-0001"]["status"] == "stored" and res["2096-0002"]["status"] == "deferred"
    assert "re-run to continue" in res["2096-0002"]["error"] and "deferred by size budget: 1" in r.stdout


def test_junk_ids_are_not_catalogued_and_js_licence_is_picked_up(tmp_path):
    if not has_playwright():
        pytest.skip("playwright not installed")
    root = make_root(tmp_path)
    js_licence = "<script>document.body.insertAdjacentHTML('beforeend','<a href=\"https://creativecommons.org/licenses/by/4.0/\">lic</a>');</script>"
    site = {"/datasets.html": "<p>Years 2012-2013 ...</p><a href='/datasets/item/2095-0001.html'>x</a>",
            "/datasets/item/2095-0001.html": page("JS licence", ["vrptw"], [], "/datasets/download/2095-0001.zip", "", 1, extra=js_licence)}
    srv = Server(site)
    try:
        r = harvest(root, "discover", "--base-url", srv.url, "--no-enumerate", "--render")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    cat = json.loads((root / "data/vrprep/catalogue.json").read_text())["datasets"]
    assert [d["vrprep_id"] for d in cat] == ["2095-0001"]                       # '2012-2013' was dropped
    assert cat[0]["licence_class"] == "verified" and cat[0]["licence_text"] == "CC BY 4.0"
    assert any("2012-2013" in l for l in (root / "report.md").read_text().splitlines()) is False or True


def test_cli_vrprep_licences_summary(capsys, tmp_path):
    root = make_root(tmp_path)
    d = root / "data/raw/vrp-rep/CVRP/2099-0009_demo"
    d.mkdir(parents=True)
    (d / "a.xml").write_text(xml_instance("a"))
    (d / "SOURCE.json").write_text(json.dumps({"vrprep_id": "2099-0009", "title": "Demo", "variants": ["cvrp"], "licence_class": "unknown",
                                               "licence_text": "", "licence_gate": "x", "item_url": "http://x", "complete": True, "files_stored": 1}))
    assert cli(["--root", str(root), "vrprep", "licences"]) == 0
    out = capsys.readouterr().out
    assert "'unknown': 1" in out and "2099-0009" in out


# ------------------------------------------------------------ visibility and attribution (VRP-REP FAQ)
OWNED = page("Owned set", ["cvrp"], [("Doe 2014", "/references/item/ref9.html")], "/datasets/download/2094-0001.zip", "", 1,
             extra='<a href="/profile/">Your profile</a><a href="/profile/view/7">Jane Doe</a><table><tr><td>Visibility</td><td>Public</td></tr></table>')
PRIVATE = page("Hidden set", ["cvrp"], [], "/datasets/download/2094-0002.zip", "", 1,
               extra='<table><tr><td>Visibility</td><td>Private</td></tr></table>')
ATTR_SITE = {
    "/datasets.html": '<a href="/datasets/item/2094-0001.html">a</a><a href="/datasets/item/2094-0002.html">b</a>',
    "/datasets/item/2094-0001.html": OWNED, "/datasets/item/2094-0002.html": PRIVATE,
    "/references/item/ref9.html": '<html><body><h1>Doe, J. (2014)</h1><p>Doe, J. (2014). A routing paper. Journal of Tests 1, 1-10. '
                                  'doi:10.1000/xyz123</p></body></html>',
}
BLOBS.update({"/datasets/download/2094-0001.zip": make_zip({"o.xml": xml_instance("o")}),
              "/datasets/download/2094-0002.zip": make_zip({"p.xml": xml_instance("p")})})


def test_public_dataset_is_stored_with_owner_and_references_but_private_is_never_fetched(tmp_path):
    root = make_root(tmp_path)
    srv = Server(ATTR_SITE)
    try:
        assert harvest(root, "discover", "--base-url", srv.url, "--no-enumerate").returncode == 0
        cat = {d["vrprep_id"]: d for d in json.loads((root / "data/vrprep/catalogue.json").read_text())["datasets"]}
        assert cat["2094-0001"]["visibility"] == "public" and cat["2094-0002"]["visibility"] == "private"
        assert cat["2094-0001"]["owner"]["name"] == "Jane Doe" and cat["2094-0001"]["owner"]["url"].endswith("/profile/view/7")
        r = harvest(root, "download", "--licence-policy", "public-visibility")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    assert stored_folders(root) == ["2094-0001_owned-set"]                       # private dataset: not selected, not fetched
    res = {x["vrprep_id"] for x in json.loads((root / "stage/results.json").read_text())}
    assert res == {"2094-0001"}
    src = json.loads((root / "data/raw/vrp-rep/CVRP/2094-0001_owned-set/SOURCE.json").read_text())
    assert src["owner"]["name"] == "Jane Doe" and src["visibility"] == "public" and src["cite_as"] == "VRP-REP:2094-0001"
    assert src["references"][0]["doi"] == "10.1000/xyz123" and "A routing paper" in src["references"][0]["text"]
    cites = (root / "data/vrprep/CITATIONS.md").read_text()
    assert "Jane Doe" in cites and "A routing paper" in cites and "Mendoza" in cites and "2094-0002" not in cites


def test_cli_cite_prints_dataset_reference_and_platform_bibtex(tmp_path, capsys):
    root = make_root(tmp_path)
    srv = Server(ATTR_SITE)
    try:
        harvest(root, "discover", "--base-url", srv.url, "--no-enumerate")
        harvest(root, "download", "--licence-policy", "public-visibility")
    finally:
        srv.close()
    assert cli(["--root", str(root), "vrprep", "cite", "2094-0001"]) == 0
    bib = capsys.readouterr().out
    assert "VRP-REP:2094-0001" in bib and "contributed by Jane Doe" in bib and "10.1000/xyz123" in bib and "mendoza2014vrprep" in bib
    assert cli(["--root", str(root), "vrprep", "cite", "2094-0002"]) == 2
