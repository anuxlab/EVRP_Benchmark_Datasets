"""The public-sources pipeline: adapters (git, numbered files, page link, archive, vrplib) with local stand-ins for the web."""
import functools
import http.server
import importlib.util
import io
import json
import hashlib
import os
import tarfile
import lzma
import time
import shutil
import socketserver
import subprocess
import sys
import threading
import types
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_module(root):
    os.environ["EVRP_ROOT"] = str(root)
    spec = importlib.util.spec_from_file_location("public_sources_under_test", ROOT / "scripts" / "public_sources.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def make_root(tmp_path, sources):
    root = tmp_path / "repo"
    (root / "acquisition").mkdir(parents=True)
    (root / "data/raw").mkdir(parents=True)
    (root / "acquisition/public_sources.json").write_text(json.dumps({"sources": sources}))
    return root


def src(id_, adapter, **kw):
    return {"id": id_, "name": f"Source {id_}", "variant": "VRPTW", "folder": f"FOLDER_{id_}", "adapter": adapter,
            "authors": "A", "citation": "C", "cited_source_link": "http://x", "verified": True, **kw}


def args(m, **kw):
    return types.SimpleNamespace(source=kw.get("source"), all=kw.get("all", False), try_all=kw.get("try_all", False), source_minutes=kw.get("source_minutes", 15), budget_minutes=kw.get("budget_minutes", 0), events=kw.get("events"), debug_dir=kw.get("debug_dir"), results=kw.get("results"), max_file_mb=kw.get("max_file_mb", 10.0), part_mb=kw.get("part_mb", 90.0),
                                 staging=str(kw["staging"]), report=str(kw["report"]))


class Site:
    def __init__(self, files, pages=None):
        self.files, self.pages = files, pages or {}
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = outer.files.get(self.path) or outer.pages.get(self.path, "").encode()
                if not body:
                    self.send_response(404); self.end_headers(); return
                self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

            def log_message(self, *a):
                pass
        self.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown(); self.httpd.server_close()


def zipbytes(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, c in files.items():
            z.writestr(n, c)
    return b.getvalue()


def test_files_adapter_downloads_numbered_files_into_the_source_folder(tmp_path):
    site = Site({f"/files/pmed{n}.txt": f"problem {n}".encode() for n in (1, 2, 3)})
    try:
        root = make_root(tmp_path, [src("PUB-T1", "files", url_template=site.url + "/files/pmed{n}.txt", range=[1, 3])])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    finally:
        site.close()
    assert r["status"] == "stored" and r["files"] == 3
    assert sorted(p.name for p in (root / "data/raw/FOLDER_PUB-T1").iterdir()) == ["pmed1.txt", "pmed2.txt", "pmed3.txt"]


def test_failures_are_reported_not_hidden(tmp_path):
    site = Site({"/files/pmed1.txt": b"ok"})
    try:
        root = make_root(tmp_path, [src("PUB-T2", "files", url_template=site.url + "/files/pmed{n}.txt", range=[1, 2])])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    finally:
        site.close()
    assert r["status"] == "failed" and "error" in r and not (root / "data/raw/FOLDER_PUB-T2").exists()


def test_large_files_are_stored_compressed_not_skipped(tmp_path):
    site = Site({"/a.zip": zipbytes({"small.txt": "x", "big.txt": "y" * 2_000_000})})
    try:
        root = make_root(tmp_path, [src("PUB-T3", "zip", url=site.url + "/a.zip")])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md", max_file_mb=1))
    finally:
        site.close()
    assert r["status"] == "stored" and r["files"] == 2 and not r["skipped_large"]
    assert r["compressed"][0]["file"] == "big.txt" and r["compressed"][0]["stored_as"] == ["big.txt.gz"]
    assert sorted(p.name for p in (root / "data/raw/FOLDER_PUB-T3").iterdir()) == ["big.txt.gz", "small.txt"]
    from evrp_bench import storage
    assert storage.read_bytes(root / "data/raw/FOLDER_PUB-T3/big.txt.gz") == b"y" * 2_000_000


def test_page_links_adapter_follows_the_named_link(tmp_path):
    site = Site({"/data/lib.zip": zipbytes({"i1.txt": "1", "sub/i2.txt": "2"})},
                {"/page.html": '<a href="/other.zip">Other</a><a href="/data/lib.zip">Download Library 2.0</a>'})
    try:
        root = make_root(tmp_path, [src("PUB-T4", "page_links", page=site.url + "/page.html", link_text="Download Library")])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
        bad = m.store({**m.load_sources(root)[0], "link_text": "Nothing like this"}, args(m, staging=tmp_path / "s2", report=tmp_path / "r.md"))
    finally:
        site.close()
    assert r["status"] == "stored" and sorted(p.relative_to(root / "data/raw/FOLDER_PUB-T4").as_posix() for p in (root / "data/raw/FOLDER_PUB-T4").rglob("*") if p.is_file()) == ["i1.txt", "sub/i2.txt"]
    assert bad["status"] == "failed" and "no link with text" in bad["error"]


def test_git_adapter_copies_one_folder_of_a_repository(tmp_path):
    repo = tmp_path / "origin"
    (repo / "instances").mkdir(parents=True)
    (repo / "instances/a.txt").write_text("A")
    (repo / "instances/b.txt").write_text("B")
    (repo / "other.txt").write_text("not wanted")
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    for cmd in (["git", "init", "-q"], ["git", "config", "uploadpack.allowFilter", "true"], ["git", "add", "-A"], ["git", "commit", "-qm", "x"]):
        subprocess.run(cmd, cwd=repo, check=True, env=env, capture_output=True)
    root = make_root(tmp_path, [src("PUB-T5", "git", repo=f"file://{repo}", path="instances")])
    m = load_module(root)
    r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    missing = m.store({**m.load_sources(root)[0], "path": "nope"}, args(m, staging=tmp_path / "s2", report=tmp_path / "r.md"))
    assert r["status"] == "stored" and sorted(p.name for p in (root / "data/raw/FOLDER_PUB-T5").iterdir()) == ["a.txt", "b.txt"]
    assert missing["status"] == "failed"


def test_vrplib_adapter_with_a_stand_in_package(tmp_path):
    fake = types.ModuleType("vrplib")
    fake.list_names = lambda vrp_type=None: ["X-n101-k25", "X-n106-k14"]
    fake.download_instance = lambda name, path: Path(path).write_text(f"instance {name}")
    fake.download_solution = lambda name, path: (_ for _ in ()).throw(RuntimeError("no solution")) if name.endswith("k14") else Path(path).write_text("sol")
    sys.modules["vrplib"] = fake
    try:
        root = make_root(tmp_path, [src("PUB-T6", "vrplib", vrp_type="cvrp", with_solutions=True)])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    finally:
        del sys.modules["vrplib"]
    assert r["status"] == "stored" and sorted(p.name for p in (root / "data/raw/FOLDER_PUB-T6").iterdir()) == [
        "X-n101-k25.sol", "X-n101-k25.vrp", "X-n106-k14.vrp"]                    # an instance without a solution is still kept


def test_download_command_selects_by_id_or_all_verified(tmp_path):
    site = Site({"/f/1.txt": b"x"})
    try:
        root = make_root(tmp_path, [src("PUB-T7", "files", urls=[site.url + "/f/1.txt"]),
                                    {**src("PUB-T8", "files", urls=[site.url + "/f/1.txt"]), "verified": False}])
        m = load_module(root)
        a = args(m, all=True, staging=tmp_path / "s", report=tmp_path / "r.md")
        assert m.cmd_download(a) == 0
        assert (root / "data/raw/FOLDER_PUB-T7").is_dir() and not (root / "data/raw/FOLDER_PUB-T8").exists()   # unverified needs its id
        a2 = args(m, source="pub-t8", staging=tmp_path / "s", report=tmp_path / "r.md")
        assert m.cmd_download(a2) == 0 and (root / "data/raw/FOLDER_PUB-T8").is_dir()
        assert m.cmd_download(args(m, staging=tmp_path / "s", report=tmp_path / "r.md")) == 2                   # nothing selected
    finally:
        site.close()


def test_the_shipped_config_is_sound():
    cfg = json.loads((ROOT / "acquisition/public_sources.json").read_text())["sources"]
    assert len({s["id"] for s in cfg}) == len(cfg) and len({s["folder"] for s in cfg}) == len(cfg)
    for s in cfg:
        assert s["adapter"] in {"vrplib", "git", "files", "zip", "page_links", "cvrplib_site", "page_files", "s3_public", "zenodo", "mendeley", "dryad", "manual"} and s["variant"] and s["source_url"].startswith("http")
        assert {"authors", "citation", "cited_source_link", "verified"} <= set(s)


def test_cvrplib_site_adapter_reads_instances_by_id_and_stops_after_a_gap(tmp_path):
    inst = lambda n: f"NAME : {n}\nTYPE : CVRP\nDIMENSION : 3\n".encode()
    site = Site({"/dl/instance/1": inst("A-n32-k5"), "/dl/instance/2": inst("X-n101-k25"), "/dl/bks/2": b"Route #1: 1\nCost 5\n"})
    try:
        root = make_root(tmp_path, [src("PUB-T6", "cvrplib_site", base=site.url + "/dl", id_range=[1, 40], max_miss=3, delay=0, with_solutions=True)])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
        none = m.store({**m.load_sources(root)[0], "base": site.url + "/nothing", "max_miss": 2}, args(m, staging=tmp_path / "s2", report=tmp_path / "r.md"))
    finally:
        site.close()
    assert r["status"] == "stored" and r["files"] == 3
    assert sorted(p.name for p in (root / "data/raw/FOLDER_PUB-T6").iterdir()) == ["A-n32-k5.vrp", "X-n101-k25.sol", "X-n101-k25.vrp"]
    assert none["status"] == "failed" and "no instance found" in none["error"]


def test_manual_sources_are_listed_but_never_downloaded_or_picked_by_all(tmp_path):
    root = make_root(tmp_path, [src("PUB-T7", "manual", source_url="http://x", note="big"), src("PUB-T8", "files", url_template="http://127.0.0.1:9/{n}", range=[1, 1])])
    m = load_module(root)
    r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    assert r["status"] == "failed" and r["error"].startswith("AcquisitionError: listed only")
    assert not (root / "data/raw/FOLDER_PUB-T7").exists()
    code = m.cmd_download(args(m, all=True, staging=tmp_path / "s3", report=tmp_path / "r2.md"))
    assert "PUB-T7" not in (tmp_path / "r2.md").read_text()


def test_page_files_adapter_takes_matching_links_and_extracts_zip_archives(tmp_path):
    site = Site({"/d/a.txt": b"A", "/d/b.txt": b"B", "/d/set1.zip": zipbytes({"x1.txt": "1"}), "/d/set2.zip": zipbytes({"x2.txt": "2"})},
                {"/list.html": '<a href="d/a.txt">a</a><a href="/d/b.txt">b</a><a href="d/a.txt">again</a><a href="d/set1.zip">s1</a><a href="d/set2.zip">s2</a><a href="/skip.pdf">pdf</a>'})
    try:
        root = make_root(tmp_path, [src("PUB-T9", "page_files", page=site.url + "/list.html", pattern=r"\.(txt|zip)$", delay=0)])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
        one = m.store({**m.load_sources(root)[0], "pattern": r"\.txt$", "max_files": 1}, args(m, staging=tmp_path / "s2", report=tmp_path / "r.md"))
        none = m.store({**m.load_sources(root)[0], "pattern": r"\.nothing$"}, args(m, staging=tmp_path / "s3", report=tmp_path / "r.md"))
    finally:
        site.close()
    folder = root / "data/raw/FOLDER_PUB-T9"
    assert r["status"] == "stored"
    assert sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()) == ["a.txt", "b.txt", "set1/x1.txt", "set2/x2.txt"]
    assert one["status"] == "stored" and none["status"] == "failed" and "no link matching" in none["error"]


def test_git_adapter_can_take_a_whole_repository_filtered_by_extension(tmp_path):
    repo = tmp_path / "origin"
    (repo / "a/b").mkdir(parents=True)
    (repo / "a/one.vrp").write_text("1"); (repo / "a/b/two.vrp").write_text("2"); (repo / "a/one.sol").write_text("s"); (repo / "code.py").write_text("no")
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    for cmd in (["git", "init", "-q"], ["git", "config", "uploadpack.allowFilter", "true"], ["git", "add", "-A"], ["git", "commit", "-qm", "x"]):
        subprocess.run(cmd, cwd=repo, check=True, env=env, capture_output=True)
    root = make_root(tmp_path, [src("PUB-T10", "git", repo=f"file://{repo}", path=".", include_ext=[".vrp"])])
    m = load_module(root)
    r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    folder = root / "data/raw/FOLDER_PUB-T10"
    assert r["status"] == "stored" and sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()) == ["a/b/two.vrp", "a/one.vrp"]


def test_s3_public_adapter_measures_the_size_first_and_refuses_above_the_limit(tmp_path, monkeypatch):
    bucket = tmp_path / "bucket"
    (bucket / "train").mkdir(parents=True)
    (bucket / "train/r1.json").write_text("x" * 1000)
    (bucket / "train/r2.json").write_text("y" * 1000)
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "aws").write_text('#!/bin/bash\nB="%s"\nif [ "$2" = "ls" ]; then find "$B" -type f | sed "s|^|2026-01-01 00:00:00 1000 |"; echo; echo "Total Objects: 2"; echo "   Total Size: 2000"; exit 0; fi\n'
                              'if [ "$2" = "sync" ]; then cp -r "$B"/. "$4"/; exit 0; fi\nexit 2\n' % bucket)
    (fake / "aws").chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake}{os.pathsep}{os.environ['PATH']}")
    root = make_root(tmp_path, [src("PUB-T11", "s3_public", s3_uri="s3://example/prefix/", max_total_mb=1)])
    m = load_module(root)
    r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    small = m.store({**m.load_sources(root)[0], "max_total_mb": 0.001}, args(m, staging=tmp_path / "s2", report=tmp_path / "r.md"))
    assert r["status"] == "stored" and r["files"] == 2
    assert small["status"] == "failed" and "above max_total_mb" in small["error"]


def test_try_all_selects_unverified_sources_but_never_listed_only_ones(tmp_path):
    site = Site({"/f/1.txt": b"1"})
    try:
        root = make_root(tmp_path, [src("PUB-T12", "files", urls=[site.url + "/f/1.txt"], verified=False), src("PUB-T13", "manual", source_url="http://x"),
                                    src("PUB-T14", "files", urls=[site.url + "/f/missing.txt"], verified=False)])
        m = load_module(root)
        assert m.cmd_download(args(m, all=True, staging=tmp_path / "s0", report=tmp_path / "r0.md")) == 2        # nothing is verified
        code = m.cmd_download(args(m, try_all=True, staging=tmp_path / "s1", report=tmp_path / "r1.md"))
    finally:
        site.close()
    report = (tmp_path / "r1.md").read_text()
    assert code == 0 and "PUB-T12" in report and "PUB-T14" in report and "PUB-T13" not in report and "Stored: 1 of 2" in report


def _hang(src, stage):
    time.sleep(30)


def _hang_and_swallow(src, stage):
    while True:                                    # like the id loops of the real adapters: a broad except that would hide a timeout
        try:
            time.sleep(0.05)
        except Exception:                          # noqa: BLE001
            pass


def test_a_source_that_hangs_is_stopped_and_the_next_one_still_runs(tmp_path, capsys):
    site = Site({"/f/1.txt": b"1"})
    try:
        root = make_root(tmp_path, [src("PUB-T20", "hang", time_limit_min=0.01), src("PUB-T21", "hang_swallow", time_limit_min=0.01),
                                    src("PUB-T22", "files", urls=[site.url + "/f/1.txt"])])
        m = load_module(root)
        m.ADAPTERS["hang"], m.ADAPTERS["hang_swallow"] = _hang, _hang_and_swallow
        calls = []
        real = m.write_report
        m.write_report = lambda *a, **k: (calls.append(1), real(*a, **k))[1]
        t0 = time.monotonic()
        code = m.cmd_download(args(m, source="PUB-T20,PUB-T21,PUB-T22", staging=tmp_path / "s", report=tmp_path / "r.md"))
    finally:
        site.close()
    out = capsys.readouterr().out
    report = (tmp_path / "r.md").read_text()
    assert time.monotonic() - t0 < 10 and code == 0
    assert report.count("timed out") == 2 and "| stored |" in report
    assert "[1/3] PUB-T20" in out and "[3/3] PUB-T22 stored" in out          # progress lines
    assert len(calls) == 4                                                    # a report after every source, then the final one
    assert not (root / "data/raw/FOLDER_PUB-T20").exists()


def test_the_time_budget_stops_new_sources_from_starting(tmp_path):
    root = make_root(tmp_path, [src("PUB-T23", "hang"), src("PUB-T24", "hang")])
    m = load_module(root)
    m.ADAPTERS["hang"] = _hang
    m.cmd_download(args(m, source="PUB-T23,PUB-T24", staging=tmp_path / "s", report=tmp_path / "r.md", budget_minutes=0.01))
    report = (tmp_path / "r.md").read_text()
    assert "timed out" in report and "not attempted" in report and "time budget used up" in report


def test_cvrplib_site_treats_html_answers_as_misses(tmp_path):
    html = b"<!DOCTYPE html><html><body>Not found</body></html>"
    inst = lambda n: f"NAME : {n}\nDIMENSION : 3\n".encode()
    site = Site({f"/dl/instance/{i}": html for i in range(1, 30)} | {"/dl/instance/1": inst("A"), "/dl/instance/4": inst("B")})
    try:
        root = make_root(tmp_path, [src("PUB-T25", "cvrplib_site", base=site.url + "/dl", id_range=[1, 29], max_miss=3, delay=0)])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
        only_html = m.store({**m.load_sources(root)[0], "id_range": [5, 29]}, args(m, staging=tmp_path / "s2", report=tmp_path / "r.md"))
    finally:
        site.close()
    assert r["status"] == "stored" and r["files"] == 2          # ids 2-3 are HTML (2 misses, below 3), id 4 is valid, then 3 misses stop it
    assert only_html["status"] == "failed" and "no instance found" in only_html["error"]


def _events(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def test_the_log_tells_the_whole_story_of_a_successful_source(tmp_path, capsys):
    site = Site({"/f/1.txt": b"hello", "/f/2.txt": b"world!"})
    try:
        root = make_root(tmp_path, [src("PUB-T30", "files", urls=[site.url + "/f/1.txt", site.url + "/f/2.txt"])])
        m = load_module(root)
        code = m.cmd_download(args(m, source="PUB-T30", staging=tmp_path / "s", report=tmp_path / "r.md", events=tmp_path / "ev.jsonl",
                                   debug_dir=tmp_path / "dbg", results=tmp_path / "res.json"))
    finally:
        site.close()
    out = capsys.readouterr().out
    assert code == 0
    for needle in ("python ", "data/raw before the run", "options: source='PUB-T30'", "=== [1/1] PUB-T30 ===", "START files", "config {", "time limit 15.0 min",
                   "download http://", "-> 1.txt", "sha256", "download phase done", "stored 2 files", "END stored", "RUN DONE"):
        assert needle in out, needle
    res = json.loads((tmp_path / "res.json").read_text())
    r = res["sources"][0]
    assert res["final"] is True and r["status"] == "stored" and r["files"] == 2 and r["seconds"] >= 0
    assert r["http"]["downloads"] == 2 and r["http"]["bytes"] == 11 and r["http"]["failures"] == 0 and r["http"]["status"] == {"200": 2}
    assert r["config"]["adapter"] == "files" and "urls" in r["config"]
    d = {x["path"]: x for x in r["file_details"]}
    assert d["1.txt"]["sha256"] == hashlib.sha256(b"hello").hexdigest() and d["2.txt"]["bytes"] == 6 and d["1.txt"]["action"] == "copied"
    events = _events(tmp_path / "ev.jsonl")
    kinds = [e["kind"] for e in events]
    assert kinds[0] == "run_start" and kinds[-1] == "run_end" and {"source_start", "http", "source_stored", "source_end"} <= set(kinds)
    assert events[0]["environment"]["version"] and "python" in events[0]["environment"]
    http = [e for e in events if e["kind"] == "http"]
    assert len(http) == 2 and all(e["url"].startswith("http://") and e["ok"] and e["source"] == "PUB-T30" for e in http)


def test_a_failure_leaves_traceback_server_answer_hint_and_evidence(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    site = Site({"/f/1.txt": b"x"}, {"/list.html": '<a href="a.pdf">a</a>'})
    try:
        root = make_root(tmp_path, [src("PUB-T31", "files", urls=[site.url + "/f/missing.txt"]),
                                    src("PUB-T32", "page_files", page=site.url + "/list.html", pattern=r"\.zip$", delay=0)])
        m = load_module(root)
        code = m.cmd_download(args(m, source="PUB-T31,PUB-T32", staging=tmp_path / "s", report=tmp_path / "r.md", events=tmp_path / "ev.jsonl",
                                   debug_dir=tmp_path / "dbg", results=tmp_path / "res.json"))
    finally:
        site.close()
    out = capsys.readouterr().out
    assert code == 1
    assert "FAILED in the download phase" in out and "diagnosis of" in out and "hint: link not found" in out
    assert "::error title=PUB-T31 failed::" in out and "::group::" in out                                        # annotations and folding in Actions
    r1, r2 = json.loads((tmp_path / "res.json").read_text())["sources"]
    assert "Traceback" in r1["traceback"] and r1["diagnosis"]["status"] == 404 and r1["http"]["failures"] == 1 and r1["http"]["status"] == {"404": 1}
    assert "traceback.txt" in " ".join(r1["debug_files"]) and "diagnosis.json" in " ".join(r1["debug_files"])
    assert "no link matching" in r2["error"] and (tmp_path / "dbg/PUB-T32/page.html").read_text().startswith("<a href")    # the page that had no match
    assert "fix pattern" in r2["hint"]
    report = (tmp_path / "r.md").read_text()
    assert "**next:**" in report and "Where to look for each source" in report and "PUB-T31" in report and "server said: 404" in report
    assert any(e["kind"] == "diagnosis" and e["status"] == 404 for e in _events(tmp_path / "ev.jsonl"))


def test_runlog_saves_capped_debug_files_and_valid_event_lines(tmp_path):
    import runlog
    log = runlog.RunLog(events=tmp_path / "e.jsonl", debug_dir=tmp_path / "d")
    log.tag = "PUB-X"
    log.event("something", value=3, path=Path("a/b"))
    path = log.save_debug("big page.html", "x" * 500, limit=100)
    assert Path(path).stat().st_size == 100 and path.endswith("PUB-X/big_page.html")
    lines = [json.loads(l) for l in (tmp_path / "e.jsonl").read_text().splitlines()]
    assert lines[0]["kind"] == "something" and lines[0]["source"] == "PUB-X" and lines[0]["path"] == "a/b" and lines[1]["truncated"] is True


def test_hints_name_the_next_step_for_the_usual_failures(tmp_path):
    root = make_root(tmp_path, [])
    m = load_module(root)
    for error, word in (("AcquisitionError: HTTP 403 for http://x", "blocks automated"), ("SourceTimeout: timed out after 15.0 min", "time_limit_min"),
                        ("AcquisitionError: no instance found at x", "URL scheme"), ("AcquisitionError: Network error for x", "DNS"), ("weird", "")):
        assert word in m.hint_for(error), error


def test_zenodo_adapter_downloads_the_files_of_a_record_and_extracts_zips(tmp_path):
    zipped = zipbytes({"inst/a1.txt": "1", "inst/a2.txt": "2"})
    site = Site({"/f/readme.csv": b"x,y\n", "/f/set.zip": zipped}, {})
    meta = {"doi": "10.5281/zenodo.555", "metadata": {"title": "Two-echelon EVRP"}, "files": [
        {"key": "readme.csv", "size": 4, "checksum": "md5:1", "links": {"self": site.url + "/f/readme.csv"}},
        {"key": "set.zip", "size": len(zipped), "checksum": "md5:2", "links": {"self": site.url + "/f/set.zip"}}]}
    site.files["/api/records/555"] = json.dumps(meta).encode()
    try:
        root = make_root(tmp_path, [src("PUB-T40", "zenodo", record="555", base=site.url)])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
        too_big = m.store({**m.load_sources(root)[0], "max_total_mb": 0.000001}, args(m, staging=tmp_path / "s2", report=tmp_path / "r.md"))
        none = m.store({**m.load_sources(root)[0], "pattern": r"\.nothing$"}, args(m, staging=tmp_path / "s3", report=tmp_path / "r.md"))
    finally:
        site.close()
    folder = root / "data/raw/FOLDER_PUB-T40"
    assert r["status"] == "stored" and sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()) == ["inst/a1.txt", "inst/a2.txt", "readme.csv"]
    assert too_big["status"] == "failed" and "above max_total_mb" in too_big["error"] and none["status"] == "failed" and "no file matching" in none["error"]


def test_mendeley_adapter_uses_the_zip_and_falls_back_to_the_file_list(tmp_path):
    zipped = zipbytes({"inst/e1.txt": "1"})
    ok = Site({"/public-api/zip/abc123/download/1": zipped})
    try:
        root = make_root(tmp_path, [src("PUB-T41", "mendeley", dataset="abc123", version=1, base=ok.url)])
        m = load_module(root)
        r1 = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    finally:
        ok.close()
    assert r1["status"] == "stored" and (root / "data/raw/FOLDER_PUB-T41/inst/e1.txt").exists()
    files = Site({"/public-files/datasets/abc123/files/f2/file_downloaded": b"B"})
    files.files["/public-api/datasets/abc123/files?folder_id=root&version=1"] = json.dumps([{"id": "f1", "filename": "a.csv", "content_details": {"download_url": files.url + "/direct/a.csv"}},
                                                                   {"id": "f2", "filename": "b.csv"}]).encode()
    files.files["/direct/a.csv"] = b"A"
    try:
        root2 = make_root(tmp_path / "two", [src("PUB-T42", "mendeley", dataset="abc123", version=1, base=files.url)])
        m2 = load_module(root2)
        r2 = m2.store(m2.load_sources(root2)[0], args(m2, staging=tmp_path / "s2", report=tmp_path / "r2.md"))
        bad = m2.store({**m2.load_sources(root2)[0], "dataset": "nothere"}, args(m2, staging=tmp_path / "s3", report=tmp_path / "r3.md"))
    finally:
        files.close()
    folder = root2 / "data/raw/FOLDER_PUB-T42"
    assert r2["status"] == "stored" and sorted(p.name for p in folder.iterdir()) == ["a.csv", "b.csv"]
    assert bad["status"] == "failed" and "every strategy failed" in bad["error"] and "zip:" in bad["error"] and "file list:" in bad["error"]


def test_dryad_adapter_takes_the_dataset_zip(tmp_path):
    site = Site({"/api/v2/datasets/doi%3A10.5061%2Fdryad.xyz/download": zipbytes({"data/p1.csv": "1"})})
    try:
        root = make_root(tmp_path, [src("PUB-T43", "dryad", doi="10.5061/dryad.xyz", base=site.url)])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    finally:
        site.close()
    assert r["status"] == "stored" and (root / "data/raw/FOLDER_PUB-T43/data/p1.csv").exists()


def test_page_files_can_exclude_links_by_pattern(tmp_path):
    site = Site({"/z/keep1.zip": zipbytes({"a.txt": "1"}), "/z/S-C1-200.zip": zipbytes({"b.txt": "2"}), "/z/all.zip": zipbytes({"c.txt": "3"})},
                {"/p.html": '<a href="z/keep1.zip">1</a><a href="z/S-C1-200.zip">2</a><a href="z/all.zip">3</a>'})
    try:
        root = make_root(tmp_path, [src("PUB-T44", "page_files", page=site.url + "/p.html", pattern=r"\.zip$", exclude=r"/S-[A-Z0-9]+-\d+\.zip$|/all\.zip$", delay=0)])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    finally:
        site.close()
    assert r["status"] == "stored" and [p.name for p in (root / "data/raw/FOLDER_PUB-T44").rglob("*") if p.is_file()] == ["a.txt"]


def test_s3_adapter_logs_the_size_by_folder_even_when_it_refuses(tmp_path, monkeypatch, capsys):
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "aws").write_text('#!/bin/bash\nif [ "$2" = "ls" ]; then\n'
        'echo "2026-01-01 00:00:00 3000000 almrrc2021/train/model_build_inputs/route_data.json"\n'
        'echo "2026-01-01 00:00:00 9000000 almrrc2021/train/model_build_inputs/travel_times.json"\n'
        'echo "2026-01-01 00:00:00 1000000 almrrc2021/eval/model_apply_inputs/new_route_data.json"\n'
        'echo; echo "Total Objects: 3"; echo "   Total Size: 13000000"; exit 0; fi\nexit 2\n')
    (fake / "aws").chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake}{os.pathsep}{os.environ['PATH']}")
    root = make_root(tmp_path, [src("PUB-T45", "s3_public", s3_uri="s3://x/almrrc2021/", max_total_mb=1)])
    m = load_module(root)
    r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    out = capsys.readouterr().out
    assert r["status"] == "failed" and "above max_total_mb" in r["error"]
    assert "size by folder" in out
    assert any("11.4 MB" in l and l.rstrip().endswith("almrrc2021/train/model_build_inputs/") for l in out.splitlines())      # 3 MB + 9 MB in one folder
    assert any("1.0 MB" in l and l.rstrip().endswith("almrrc2021/eval/model_apply_inputs/") for l in out.splitlines())
    assert "largest files: travel_times.json 9 MB" in out or "largest files: travel_times.json 9 MB" in out.replace("  ", " ")


def _tar_bytes(files, compression=""):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:" + compression) as tf:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def test_links_with_spaces_are_percent_encoded(tmp_path):
    site = Site({"/f/two%20words.txt": b"x"})
    try:
        root = make_root(tmp_path, [src("PUB-T50", "files", urls=[site.url + "/f/two words.txt"])])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    finally:
        site.close()
    assert r["status"] == "stored" and (root / "data/raw/FOLDER_PUB-T50/two words.txt").exists()
    assert m.quote_url("https://x.org/a b/c d.zip?q=1 2") == "https://x.org/a%20b/c%20d.zip?q=1%202" and m.quote_url("https://x.org/a%20b") == "https://x.org/a%20b"


def test_page_files_extracts_tar_archives_of_every_kind(tmp_path):
    inner = {"inst/one.txt": b"1", "inst/two.txt": b"2"}
    site = Site({"/a.tar.gz": _tar_bytes(inner, "gz"), "/b.tar.xz": _tar_bytes(inner, "xz"), "/c.tar.lzma": lzma.compress(_tar_bytes(inner), format=lzma.FORMAT_ALONE),
                 "/d.tgz": _tar_bytes(inner, "gz")},
                {"/p.html": '<a href="a.tar.gz">a</a><a href="b.tar.xz">b</a><a href="c.tar.lzma">c</a><a href="d.tgz">d</a>'})
    try:
        root = make_root(tmp_path, [src("PUB-T51", "page_files", page=site.url + "/p.html", pattern=r"\.(tar\.gz|tar\.xz|tar\.lzma|tgz)$", delay=0)])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    finally:
        site.close()
    folder = root / "data/raw/FOLDER_PUB-T51"
    got = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())
    assert r["status"] == "stored", r.get("error")
    assert got == [f"{n}/inst/{f}.txt" for n in ("a", "b", "c", "d") for f in ("one", "two")], got


def test_tidy_removes_extraction_leftovers_and_junk_and_is_repeatable(tmp_path):
    root = make_root(tmp_path, [])
    m = load_module(root)
    f = tmp_path / "ds"
    (f / "sub").mkdir(parents=True)
    (f / "sub/a.zip").write_bytes(b"zip")
    (f / "sub/a.zip.extracted").write_text("extracted\n")
    (f / "sub/a_contents/x").mkdir(parents=True)
    (f / "sub/a_contents/x/1.txt").write_text("1")
    (f / "b.tar.gz").write_bytes(b"t")
    (f / "b.tar.gz.extracted").write_text("extracted\n")
    (f / "b_contents").mkdir()
    (f / "b_contents/2.txt").write_text("2")
    (f / "desktop.ini").write_text("x")
    (f / "sub/Thumbs.db").write_text("x")
    (f / "__MACOSX").mkdir()
    (f / "__MACOSX/._junk").write_text("x")
    (f / "keep.txt").write_text("k")
    (f / "c.zip").write_bytes(b"zip-without-contents")          # an archive that was never extracted must stay
    first = m.tidy_folder(f)
    names = sorted(p.relative_to(f).as_posix() for p in f.rglob("*") if p.is_file())
    assert names == ["b/2.txt", "c.zip", "keep.txt", "sub/a/x/1.txt"], names
    assert first == {"markers": 2, "archives": 2, "junk": 3, "rar": 0}
    assert m.tidy_folder(f) == {"markers": 0, "archives": 0, "junk": 0, "rar": 0}


def test_tidy_keeps_the_contents_folder_when_a_file_has_the_target_name(tmp_path):
    root = make_root(tmp_path, [])
    m = load_module(root)
    f = tmp_path / "ds"
    (f / "v2_contents").mkdir(parents=True)
    (f / "v2_contents/1.txt").write_text("1")
    (f / "v2").write_text("a file called v2")                   # the Zenodo case: an extensionless file next to the zip
    (f / "v2.zip").write_bytes(b"z")
    (f / "v2.zip.extracted").write_text("extracted\n")
    m.tidy_folder(f)
    assert (f / "v2").is_file() and (f / "v2_contents/1.txt").exists() and not (f / "v2.zip").exists()


def test_rar_archives_are_extracted_with_a_tool_and_kept_without_one(tmp_path, monkeypatch, capsys):
    site = Site({"/f/data.rar": b"Rar!fake", "/f/junk.txt": b"j"})
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "7z").write_text('#!/bin/bash\nfor a in "$@"; do case "$a" in -o*) d="${a#-o}";; esac; done\nmkdir -p "$d"; echo inner > "$d/inner.txt"\nexit 0\n')
    (fake / "7z").chmod(0o755)
    try:
        root = make_root(tmp_path, [src("PUB-T52", "files", urls=[site.url + "/f/data.rar", site.url + "/f/junk.txt"])])
        m = load_module(root)
        monkeypatch.setenv("PATH", f"{fake}{os.pathsep}{os.environ['PATH']}")
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
        folder = root / "data/raw/FOLDER_PUB-T52"
        assert r["status"] == "stored" and sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()) == ["data/inner.txt", "junk.txt"]
        monkeypatch.setattr(m.shutil, "which", lambda name, *a, **k: None)
        r2 = m.store({**m.load_sources(root)[0], "folder": "OTHER"}, args(m, staging=tmp_path / "s2", report=tmp_path / "r2.md"))
    finally:
        site.close()
    out = capsys.readouterr().out
    assert r2["status"] == "stored" and (root / "data/raw/OTHER/data.rar").exists() and "no 7z or bsdtar" in out


def test_junk_files_inside_downloaded_archives_are_not_stored(tmp_path):
    zipped = zipbytes({"inst/a.txt": "1", "inst/desktop.ini": "x", "__MACOSX/inst/._a.txt": "x", "inst/Thumbs.db": "x"})
    site = Site({"/z.zip": zipped})
    try:
        root = make_root(tmp_path, [src("PUB-T53", "zip", url=site.url + "/z.zip")])
        m = load_module(root)
        r = m.store(m.load_sources(root)[0], args(m, staging=tmp_path / "s", report=tmp_path / "r.md"))
    finally:
        site.close()
    assert r["status"] == "stored" and [p.name for p in (root / "data/raw/FOLDER_PUB-T53").rglob("*") if p.is_file()] == ["a.txt"]


def test_tidy_flattens_the_doubled_folder_of_a_nested_archive(tmp_path):
    root = make_root(tmp_path, [])
    m = load_module(root)
    f = tmp_path / "ds/bd7rm5fw6k-1"                         # the layout found after the Mendeley run: zip, marker, X_contents/X/files
    (f / "instances_EVRPTWMF_contents/instances_EVRPTWMF").mkdir(parents=True)
    (f / "instances_EVRPTWMF_contents/instances_EVRPTWMF/E-UK100_01.txt").write_text("1")
    (f / "instances_EVRPTWMF.zip").write_bytes(b"z")
    (f / "instances_EVRPTWMF.zip.extracted").write_text("extracted\n")
    m.tidy_folder(tmp_path / "ds")
    assert sorted(p.relative_to(tmp_path / "ds").as_posix() for p in (tmp_path / "ds").rglob("*") if p.is_file()) == ["bd7rm5fw6k-1/instances_EVRPTWMF/E-UK100_01.txt"]
