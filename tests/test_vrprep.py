"""VRP-REP pool: flat naming, XML reader, listing by variant, and the harvester against a local mock VRP-REP site.

Every test builds its own temporary repository copy (without the real catalogue or raw data), so the results do not depend
on what has been harvested into the real repository."""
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
from evrp_bench.vrprep import (norm_variant, flat_name, parse_flat_name, folder_name, parse_folder_name, instance_id, read_instance, list_vrprep_instances,
                               list_vrprep_datasets, list_vrprep_variants, load_vrprep, local_ids)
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


def make_root(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "data", root / "data", ignore=shutil.ignore_patterns("raw"))
    for f in (root / "data" / "vrprep").iterdir():                                 # the real repo may hold harvested / old files
        if f.name not in ("seed_catalogue.json", "variants.json"):
            shutil.rmtree(f) if f.is_dir() else f.unlink()
    (root / "data/raw").mkdir(parents=True)
    (root / "VERSION").write_text("test")
    return root


def put(root, variant, vid, name, xml, ext="xml", slug="", flat=False):
    """Store a file in the dataset's own folder (or, with flat=True, directly in data/raw like earlier versions)."""
    if flat:
        (root / "data/raw" / flat_name(variant, vid, name, ext)).write_text(xml)
        return
    folder = root / "data/raw" / folder_name(variant, vid, slug)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.{ext}").write_text(xml)


def raw_files(root):
    """Every file below data/raw as a relative path (folders appear as the first path part)."""
    base = root / "data/raw"
    return sorted(p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file())


# ------------------------------------------------------------ naming
def test_variant_normalisation_and_aliases():
    assert norm_variant("vrptw") == "VRPTW" and norm_variant("MC-VRP") == "MC-VRP"
    assert norm_variant("mc_vrp sd") == "MC-VRP-SD" and norm_variant(None) == "UNCLASSIFIED"
    assert norm_variant("EVRPTW") == "E-VRPTW"


def test_folder_name_roundtrip():
    n = folder_name("e-vrp-nl", "2016-0020", "Montoya E-VRP-NL (2016)!")
    assert n == "VRPREP_E-VRP-NL_2016-0020_montoya-e-vrp-nl-2016"
    assert parse_folder_name(n) == {"variant": "E-VRP-NL", "id": "2016-0020", "slug": "montoya-e-vrp-nl-2016"}
    assert folder_name("cvrp", "2014-0001") == "VRPREP_CVRP_2014-0001" and parse_folder_name("VRPREP_CVRP_2014-0001")["slug"] is None
    assert parse_folder_name("mendeley-evrptw") is None and parse_folder_name("VRPREP_notanid") is None


def test_flat_name_roundtrip():
    n = flat_name("e-vrp-nl", "2016-0020", "c101_21-final", "xml")
    assert n == "VRPREP_E-VRP-NL_2016-0020_c101_21-final.xml"
    assert parse_flat_name(n) == {"variant": "E-VRP-NL", "id": "2016-0020", "name": "c101_21-final", "ext": "xml"}
    assert parse_flat_name("c101.xml") is None and parse_flat_name("VRPREP_notanid.xml") is None
    assert instance_id("vrptw", "2014-0005", "C101") == "VRPREP/VRPTW/2014-0005/C101"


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


# ------------------------------------------------------------ catalogue / local files
def test_seed_catalogue_lists_by_variant(tmp_path):
    root = make_root(tmp_path)
    ds = list_vrprep_datasets(variant="cvrptw", root=root)
    assert {d["title"] for d in ds} >= {"Solomon_100", "Homberger"} and all("CVRPTW" in d["variants"] for d in ds)
    assert {"CVRP", "CVRPTW", "MDVRP", "PVRP", "DVRP"} <= {r["variant"] for r in list_vrprep_variants(root)}


def test_local_listing_by_dataset_folder_and_variant(tmp_path):
    root = make_root(tmp_path)
    put(root, "VRPTW", "2099-0001", "a", xml_instance("a", n=5, tw=True))
    put(root, "VRPTW", "2099-0001", "b", xml_instance("b", n=2, tw=True))
    put(root, "CVRP", "2099-0002", "c", xml_instance("c", n=8))
    put(root, "CVRP", "2099-0002", "broken", "<instance>")
    put(root, "CVRP", "2099-0002", "notes", "hello", ext="txt")                    # non-XML files are kept but not listed as instances
    (root / "data/raw/unrelated.xml").write_text(xml_instance())                    # not a VRP-REP name: ignored
    (root / "data/raw/mendeley-evrptw").mkdir()
    (root / "data/raw/mendeley-evrptw/x.xml").write_text(xml_instance())            # another dataset's folder: ignored
    put(root, "CVRP", "2099-0003", "legacy", xml_instance("legacy"), flat=True)     # file stored directly in data/raw by an earlier version
    assert len(list_vrprep_instances(root=root)) == 5 and local_ids(root) == {"2099-0001", "2099-0002", "2099-0003"}
    assert {i.id for i in list_vrprep_instances(variant="vrptw", root=root)} == {"VRPREP/VRPTW/2099-0001/a", "VRPREP/VRPTW/2099-0001/b"}
    assert [i.id for i in list_vrprep_instances(requests=(4, None), root=root)] == ["VRPREP/CVRP/2099-0002/c", "VRPREP/VRPTW/2099-0001/a"]
    assert len(list_vrprep_instances(time_windows=True, root=root)) == 2 and len(list_vrprep_instances(valid_only=True, root=root)) == 4
    assert len(list_vrprep_instances(dataset="2099-0002", root=root)) == 2
    assert load_vrprep("VRPREP/CVRP/2099-0002/c", root).n_requests == 8
    rows = {r["variant"]: r for r in list_vrprep_variants(root)}
    assert rows["VRPTW"]["local_instances"] == 2 and rows["CVRP"]["local_instances"] == 3
    assert any(d.get("vrprep_id") == "2099-0002" and d["local_instances"] == 3 for d in list_vrprep_datasets(root=root))


def test_unified_variant_index_spans_both_pools(tmp_path):
    root = make_root(tmp_path)
    shutil.copytree(ROOT / "data/raw", root / "data/raw", dirs_exist_ok=True, ignore=shutil.ignore_patterns("VRPREP_*", "vrp-rep"))
    shutil.copytree(ROOT / "acquisition", root / "acquisition")
    put(root, "E-VRPTW", "2099-0003", "e", xml_instance("e", tw=True))
    rows = list_by_variant("EVRPTW", root)                                          # alias -> E-VRPTW
    assert {r["pool"] for r in rows} == {"evrp", "vrprep"} and len(rows) == 93
    assert len(list_by_variant("E-VRPTW", root, pool="evrp")) == 92
    v = {r["variant"]: r for r in list_variants(root)}
    assert v["E-VRPTW"]["evrp_local_instances"] == 92 and v["E-VRPTW"]["vrprep_local_instances"] == 1


def test_vrprep_files_do_not_affect_the_evrp_lock(tmp_path):
    from evrp_bench import make_lock, verify_lock
    root = make_root(tmp_path)
    shutil.copytree(ROOT / "data/raw", root / "data/raw", dirs_exist_ok=True, ignore=shutil.ignore_patterns("VRPREP_*", "vrp-rep"))
    shutil.copytree(ROOT / "acquisition", root / "acquisition")
    lock = make_lock(root)
    put(root, "CVRP", "2099-0002", "c", xml_instance("c"))
    assert make_lock(root) == lock and "vrprep_instances" not in lock
    lock["vrprep_instances"] = {"VRPREP/CVRP/2099-0002/c": {"sha256": "0" * 64, "path": "data/raw/missing.xml"}}   # older lock format
    assert verify_lock(lock, root) == []


# ------------------------------------------------------------ mock VRP-REP site
def make_zip(files, evil=False):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, c in files.items():
            z.writestr(n, c)
        if evil:
            z.writestr("../escape.xml", xml_instance())
    return b.getvalue()


def page(title, variants=(), refs=(), dl=None, extra="", n=None):
    v = "".join(f'<a href="/variants/item/{s}.html">{s}</a> ' for s in variants)
    r = "".join(f'<a href="{u}">{t}</a> ' for t, u in refs)
    d = f'<a href="/datasets/download/{dl}.zip">Download dataset</a>' if dl else ""
    return (f"<html><head><title>{title} - VRP-REP</title></head><body><h1>{title}</h1>{v}<p>{n or ''} instances</p>{r}{d}{extra}"
            f"<script>var x='ignore me';</script></body></html>")


PRIVATE_FLAG = '<table><tr><td>Visibility</td><td>Private</td></tr></table>'
SITE = {
    "/datasets.html": "".join(f'<a href="/datasets/item/2099-000{i}.html">x</a>' for i in (1, 2, 4, 5, 6)),
    "/variants.html": '<a href="/variants/item/vrptw.html">VRPTW</a><a href="/variants/item/cvrp.html">CVRP</a>',
    "/datasets/item/2099-0001.html": page("Open TW set", ["vrptw", "cvrp"], [], "2099-0001", n=2),
    "/datasets/item/2099-0002.html": page("Second set", ["cvrp"], [], "2099-0002", n=1),
    "/datasets/item/2099-0004.html": page("Evil set", ["vrptw"], [], "2099-0004", n=1),
    "/datasets/item/2099-0005.html": page("Hidden set", ["cvrp"], [], "2099-0005", extra=PRIVATE_FLAG),
    "/datasets/item/2099-0006.html": page("Big file set", ["cvrp"], [], "2099-0006", n=2),
}
BIG = xml_instance("big", n=40000)                                                   # several MB
BLOBS = {
    "/datasets/download/2099-0001.zip": make_zip({"tw1.xml": xml_instance("tw1", tw=True), "sub/tw2.xml": xml_instance("tw2", n=5, tw=True), "readme.txt": "hello"}),
    "/datasets/download/2099-0002.zip": make_zip({"c1.xml": xml_instance("c1")}),
    "/datasets/download/2099-0004.zip": make_zip({"e1.xml": xml_instance("e1")}, evil=True),
    "/datasets/download/2099-0005.zip": make_zip({"p1.xml": xml_instance("p1")}),
    "/datasets/download/2099-0006.zip": make_zip({"small.xml": xml_instance("small"), "big.xml": BIG}),
}
AUTH_BLOBS = {f"/datasets/download/2098-000{i}": make_zip({f"a{i}.xml": xml_instance(f"a{i}", tw=True)}) for i in range(1, 7)}
JS_BUTTON = """<button id="dl" onclick="go()">Download</button><script>
async function go(){ const t=(await (await fetch('/api/token')).json()).token;
 const r=await fetch('/datasets/download/%s',{headers:{Authorization:'Bearer '+t}});
 const b=await r.blob(); const a=document.createElement('a'); a.href=URL.createObjectURL(b); a.download='%s.zip';
 document.body.appendChild(a); a.click(); }</script>"""


def auth_site(n=1):
    pages = {"/datasets.html": "".join(f'<a href="/datasets/item/2098-000{i}.html">x</a>' for i in range(1, n + 1))}
    for i in range(1, n + 1):
        vid = f"2098-000{i}"
        pages[f"/datasets/item/{vid}.html"] = page(f"Auth set {i}", ["vrptw"], [], None, JS_BUTTON % (vid, vid) +
                                                   f'<a href="/datasets/download/{vid}">Download (direct)</a>', 1)
    return pages


class Handler(http.server.BaseHTTPRequestHandler):
    site = SITE

    def _send(self, code, body=b"", ctype="text/html", headers=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/token":
            return self._send(200, b'{"token": "T0K3N"}', "application/json")
        if path in AUTH_BLOBS:
            if self.headers.get("Authorization") != "Bearer T0K3N":
                return self._send(401, b"", headers={"WWW-Authenticate": 'Bearer realm="vrp-rep"'})
            return self._send(200, AUTH_BLOBS[path], "application/zip")
        if path in self.site:
            val = self.site[path]
            return self._send(*(val if isinstance(val, tuple) else (200, val.encode())))
        if path in BLOBS:
            return self._send(200, BLOBS[path], "application/zip")
        self._send(404)

    def log_message(self, *a):
        pass


class Server:
    def __init__(self, site):
        self.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), type("H", (Handler,), {"site": site}))
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def harvest(root, *argv, **env):
    e = {**os.environ, "EVRP_ROOT": str(root), "PYTHONPATH": str(ROOT / "src"), **env}
    return subprocess.run([sys.executable, str(SCRIPT), *argv, "--delay", "0", "--report", str(root / "report.md"),
                           "--staging", str(root / "stage")], env=e, capture_output=True, text=True, cwd=root)


def has_playwright():
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except ImportError:
        return False


def catalogue(root):
    return {d["vrprep_id"]: d for d in json.loads((root / "data/vrprep/catalogue.json").read_text())["datasets"]}


# ------------------------------------------------------------ discovery
def test_discover_builds_catalogue_from_static_pages(tmp_path):
    root = make_root(tmp_path)
    srv = Server(SITE)
    try:
        r = harvest(root, "discover", "--base-url", srv.url, "--no-enumerate")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    d = catalogue(root)
    assert set(d) == {"2099-0001", "2099-0002", "2099-0004", "2099-0005", "2099-0006"}
    assert d["2099-0001"]["variants"] == ["vrptw", "cvrp"] and d["2099-0001"]["title"] == "Open TW set"
    assert d["2099-0001"]["download_urls"][0].endswith("/datasets/download/2099-0001.zip") and d["2099-0001"]["instances"] == 2
    assert d["2099-0005"]["visibility"] == "private" and d["2099-0001"]["visibility"] == "unknown"
    assert "ignore me" not in json.dumps(d["2099-0001"])
    gl = json.loads((root / "data/vrprep/variants.json").read_text())["variants"]
    assert "VRPTW" in gl and "CVRP" in gl
    assert not (root / "data/vrprep/references.json").exists()                      # no extra metadata files


def test_ids_found_in_plain_text_without_anchors(tmp_path):
    root = make_root(tmp_path)
    site = {**SITE, "/datasets.html": "<table><tr><td>2099-0001</td><td>Open TW set</td></tr><tr><td>2099-0002</td></tr></table>"}
    srv = Server(site)
    try:
        r = harvest(root, "discover", "--base-url", srv.url, "--no-enumerate")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    assert set(catalogue(root)) == {"2099-0001", "2099-0002"}


def test_failed_discovery_writes_diagnostics(tmp_path):
    root = make_root(tmp_path)
    site = {"/datasets.html": "<html><title>Datasets - VRP-REP</title><body><div id='app'></div></body></html>",
            "/variants.html": (403, b"<html><title>Just a moment...</title>Cloudflare</html>"), "/references.html": "<html></html>"}
    site = {k: (v if isinstance(v, tuple) else (200, v.encode())) for k, v in site.items()}
    srv = Server(site)
    try:
        r = harvest(root, "discover", "--base-url", srv.url, "--no-enumerate")
    finally:
        srv.close()
    assert r.returncode == 2 and "vrprep-debug" in r.stdout
    by = {p["label"]: p for p in json.loads((root / "vrprep-debug/probes.json").read_text())}
    assert by["static datasets.html"]["status"] == 200 and by["static datasets.html"]["anchors"] == 0
    assert by["static variants.html"]["status"] == 403 and by["static variants.html"]["blocked_hint"]
    assert not (root / "data/vrprep/catalogue.json").exists()


def test_known_ids_are_probed(tmp_path):
    root = make_root(tmp_path)
    (root / "acquisition").mkdir()
    (root / "acquisition/sources.json").write_text(json.dumps({"sources": {"X": {"adapter": "vrp_rep", "source_id": "2099-0001"}}}))
    srv = Server({k: v for k, v in SITE.items() if k.startswith("/datasets/item/")})
    try:
        r = harvest(root, "discover", "--base-url", srv.url, "--no-enumerate")
    finally:
        srv.close()
    assert "known item 2099-0001: HTTP 200" in r.stdout and list(catalogue(root)) == ["2099-0001"]


def test_discover_falls_back_to_id_enumeration(tmp_path):
    root = make_root(tmp_path)
    srv = Server({k: v for k, v in SITE.items() if k.startswith("/datasets/item/")})   # no list pages (JS-built on the real site)
    try:
        assert harvest(root, "discover", "--base-url", srv.url, "--no-enumerate").returncode == 2
        r = harvest(root, "discover", "--base-url", srv.url, "--enumerate", "2099:2099", "--max-miss", "2")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(catalogue(root)) == 5


def test_text_that_looks_like_an_id_is_not_catalogued(tmp_path):
    if not has_playwright():
        pytest.skip("playwright not installed")
    root = make_root(tmp_path)
    site = {**SITE, "/datasets.html": "<p>Years 2012-2013 and datasets</p>" + SITE["/datasets.html"]}
    srv = Server(site)
    try:
        r = harvest(root, "discover", "--base-url", srv.url, "--render", "--no-enumerate")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "2012-2013" not in catalogue(root) and "2099-0001" in catalogue(root)


# ------------------------------------------------------------ download: flat storage
def test_download_stores_flat_files_named_by_variant(tmp_path):
    root = make_root(tmp_path)
    srv = Server(SITE)
    try:
        assert harvest(root, "discover", "--base-url", srv.url, "--no-enumerate").returncode == 0
        plan = harvest(root, "plan")
        assert "2099-0001" in plan.stdout and "2099-0005" not in plan.stdout           # private datasets are never planned
        r = harvest(root, "download", "--dataset", "2099-0001,2099-0002,2099-0004,2099-0005")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    files = raw_files(root)
    assert files == ["VRPREP_CVRP_2099-0002_second-set/c1.xml",
                     "VRPREP_VRPTW_2099-0001_open-tw-set/readme.txt", "VRPREP_VRPTW_2099-0001_open-tw-set/sub-tw2.xml",
                     "VRPREP_VRPTW_2099-0001_open-tw-set/tw1.xml"]                   # one folder per dataset, primary variant in its name
    assert all(p.is_dir() for p in (root / "data/raw").iterdir()) and all(f.count("/") == 1 for f in files)   # one level, no metadata files
    assert sorted(p.name for p in (root / "data/vrprep").iterdir()) == sorted(["catalogue.json", "seed_catalogue.json", "variants.json"])
    assert not (root / "escape.xml").exists()                                          # the evil archive failed safely
    res = {x["vrprep_id"]: x for x in json.loads((root / "stage/results.json").read_text())}
    assert res["2099-0004"]["status"] == "failed" and "Unsafe ZIP member" in res["2099-0004"]["error"] and "2099-0005" not in res
    assert {i.id for i in list_vrprep_instances(variant="VRPTW", root=root)} == {"VRPREP/VRPTW/2099-0001/tw1", "VRPREP/VRPTW/2099-0001/sub-tw2"}
    assert any(d.get("vrprep_id") == "2099-0001" and d["local_instances"] == 3 for d in list_vrprep_datasets(variant="CVRP", root=root))
    # rows to paste into data/raw/README.md
    assert "Rows for `data/raw/README.md`" in r.stdout and "Open TW set (2099-0001) | VRPTW |" in r.stdout and "/datasets/item/2099-0001.html" in r.stdout


def test_already_stored_datasets_are_not_fetched_again(tmp_path):
    root = make_root(tmp_path)
    srv = Server(SITE)
    try:
        harvest(root, "discover", "--base-url", srv.url, "--no-enumerate")
        harvest(root, "download", "--dataset", "2099-0002")
        before = raw_files(root)
        again = harvest(root, "plan", "--dataset", "2099-0002")
        r = harvest(root, "download", "--dataset", "2099-0002")
    finally:
        srv.close()
    assert "2099-0002" not in again.stdout and "Selected: 0" in r.stdout and raw_files(root) == before


def test_large_files_are_stored_compressed_so_the_dataset_stays_complete(tmp_path):
    root = make_root(tmp_path)
    srv = Server(SITE)
    try:
        harvest(root, "discover", "--base-url", srv.url, "--no-enumerate")
        r = harvest(root, "download", "--dataset", "2099-0006", "--max-file-mb", "1")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    assert raw_files(root) == ["VRPREP_CVRP_2099-0006_big-file-set/big.xml.gz", "VRPREP_CVRP_2099-0006_big-file-set/small.xml"]
    assert "stored compressed" in r.stdout and "big.xml" in r.stdout and "skipped: 0" in r.stdout
    from evrp_bench import vrprep as vr
    insts = {f["name"]: f for f in vr.local_files(root)}
    assert sorted(insts) == ["big", "small"] and insts["big"]["ext"] == "xml"          # the reader sees the original name
    assert vr.read_instance(insts["big"]["path"]).errors == []                          # and can read the compressed file


def test_a_compressed_file_that_is_still_too_big_is_split_into_parts(tmp_path):
    root = make_root(tmp_path)
    srv = Server(SITE)
    try:
        harvest(root, "discover", "--base-url", srv.url, "--no-enumerate")
        r = harvest(root, "download", "--dataset", "2099-0006", "--max-file-mb", "1", "--part-mb", "0.05")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    names = raw_files(root)
    parts = [n for n in names if ".gz.part" in n]
    assert len(parts) >= 2 and parts[0].endswith(".gz.part001") and "VRPREP_CVRP_2099-0006_big-file-set/small.xml" in names
    from evrp_bench import vrprep as vr
    from evrp_bench import index as ix
    assert [f["name"] for f in vr.local_files(root)].count("big") == 1                  # one logical file, not one per part
    first = next(f for f in vr.local_files(root) if f["name"] == "big")
    assert vr.read_instance(first["path"]).errors == []


def test_seed_catalogue_triggers_discovery_first(tmp_path):
    root = make_root(tmp_path)
    srv = Server(SITE)
    try:
        r = harvest(root, "download", "--base-url", srv.url, "--dataset", "2099-0002")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "running discovery first" in r.stdout and raw_files(root) == ["VRPREP_CVRP_2099-0002_second-set/c1.xml"]


def test_download_fails_clearly_when_discovery_finds_nothing(tmp_path):
    root = make_root(tmp_path)
    r = harvest(root, "download", "--base-url", "http://127.0.0.1:9", "--no-enumerate")
    assert r.returncode == 2 and "No dataset pages found" in r.stdout and raw_files(root) == []


def test_http_401_is_recorded_with_headers_and_batch_aborts_early(tmp_path):
    root = make_root(tmp_path)
    srv = Server(auth_site(6))
    try:
        assert harvest(root, "discover", "--base-url", srv.url, "--no-enumerate").returncode == 0
        r = harvest(root, "download", "--abort-after", "2")
    finally:
        srv.close()
    assert r.returncode == 1 and "Nothing was stored" in r.stdout and raw_files(root) == []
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
        r = harvest(root, "download", "--render", VRPREP_CLICK_TIMEOUT_MS="3000")
    finally:
        srv.close()
    assert r.returncode == 0, r.stdout + r.stderr
    assert raw_files(root) == ["VRPREP_VRPTW_2098-0001_auth-set-1/a1.xml"]
    res = json.loads((root / "stage/results.json").read_text())[0]
    assert res["status"] == "stored" and res["attempts"][0]["status"] == 401        # plain HTTP failed first, the browser worked


# ------------------------------------------------------------ moving earlier layouts into dataset folders
def test_organize_moves_flat_and_nested_files_into_dataset_folders(tmp_path):
    root = make_root(tmp_path)
    (root / "data/vrprep/catalogue.json").write_text(json.dumps({"origin": "harvested", "datasets": [
        {"vrprep_id": "2014-0001", "title": "Augerat set A", "variants": ["cvrp"]}]}))
    put(root, "CVRP", "2014-0001", "A-n32", xml_instance("a"), flat=True)                 # files directly in data/raw
    put(root, "CVRP", "2014-0001", "A-n33", xml_instance("b"), flat=True)
    put(root, "CVRP", "2014-0001", "sub-A-n34", xml_instance("c"), flat=True)
    nested = root / "data/raw/vrp-rep/TWAVRP/2020-0004_twavrp-set"                        # the layout of 0.6 / 0.7
    (nested / "sub").mkdir(parents=True)
    (nested / "TWAVRP_126.xml").write_text(xml_instance("t"))
    (nested / "sub/TWAVRP_127.xml").write_text(xml_instance("t2"))
    (nested / "SOURCE.json").write_text("{}")
    (root / "data/raw/vrp-rep/NOTICE.md").write_text("x")
    for n in ("inventory.csv", "references.json", "LICENCE_REVIEW.csv", "CITATIONS.md"):
        (root / "data/vrprep" / n).write_text("x")
    (root / "data/vrprep/manual").mkdir(exist_ok=True)
    (root / "data/vrprep/manual/README.md").write_text("x")
    r = harvest(root, "organize")
    assert r.returncode == 0 and "moved 5 file(s)" in r.stdout, r.stdout + r.stderr
    assert raw_files(root) == ["VRPREP_CVRP_2014-0001_augerat-set-a/A-n32.xml", "VRPREP_CVRP_2014-0001_augerat-set-a/A-n33.xml",
                               "VRPREP_CVRP_2014-0001_augerat-set-a/sub-A-n34.xml",
                               "VRPREP_TWAVRP_2020-0004_twavrp-set/TWAVRP_126.xml", "VRPREP_TWAVRP_2020-0004_twavrp-set/sub-TWAVRP_127.xml"]
    assert not (root / "data/raw/vrp-rep").exists() and not (root / "data/vrprep/manual").exists()
    assert not any((root / "data/vrprep" / n).exists() for n in ("inventory.csv", "references.json", "LICENCE_REVIEW.csv", "CITATIONS.md"))
    assert {i.id for i in list_vrprep_instances(variant="twavrp", root=root)} == {"VRPREP/TWAVRP/2020-0004/TWAVRP_126", "VRPREP/TWAVRP/2020-0004/sub-TWAVRP_127"}
    assert len(list_vrprep_instances(variant="cvrp", root=root)) == 3
    again = harvest(root, "organize")
    assert again.returncode == 0 and "moved 0 file(s)" in again.stdout                    # idempotent


# ------------------------------------------------------------ CLI
def test_cli_variants_and_by_variant(capsys, tmp_path):
    root = make_root(tmp_path)
    shutil.copytree(ROOT / "data/raw", root / "data/raw", dirs_exist_ok=True, ignore=shutil.ignore_patterns("VRPREP_*", "vrp-rep"))
    shutil.copytree(ROOT / "acquisition", root / "acquisition")
    put(root, "VRPTW", "2099-0001", "a", xml_instance("a", tw=True))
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
