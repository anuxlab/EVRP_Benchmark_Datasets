"""The public-sources pipeline: adapters (git, numbered files, page link, archive, vrplib) with local stand-ins for the web."""
import functools
import http.server
import importlib.util
import io
import json
import os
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
    return types.SimpleNamespace(source=kw.get("source"), all=kw.get("all", False), try_all=kw.get("try_all", False), max_file_mb=kw.get("max_file_mb", 10.0), part_mb=kw.get("part_mb", 90.0),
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
        assert s["adapter"] in {"vrplib", "git", "files", "zip", "page_links", "cvrplib_site", "page_files", "s3_public", "manual"} and s["variant"] and s["source_url"].startswith("http")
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
