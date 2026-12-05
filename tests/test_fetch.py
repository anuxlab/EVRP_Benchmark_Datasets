"""`evrp fetch` (what a pip user runs) against a local server that stands in for raw.githubusercontent.com."""
import functools
import http.server
import json
import os
import socketserver
import threading
from pathlib import Path

from evrp_bench import fetch as fx
from evrp_bench import list_instances
from evrp_bench.cli import main as cli
from evrp_bench.paths import cache_dir, repo_root

ROOT = Path(__file__).resolve().parents[1]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}"


def test_fetch_one_dataset_then_list_it_from_the_downloaded_folder(tmp_path):
    httpd, base = serve()
    try:
        r = fx.fetch(["EVRP-001"], base_url=base, dest=tmp_path / "d", log=lambda *a: None)
        assert r["datasets"] == 1 and r["files"] == 17 and r["downloaded"] == 17
        assert len(list_instances(dataset="EVRP-001", root=tmp_path / "d")) == 17     # the API works on the fetched folder
        again = fx.fetch(["evrp-001"], base_url=base, dest=tmp_path / "d", log=lambda *a: None)   # ids are case-insensitive
        assert again["downloaded"] == 0                                                # nothing downloaded twice
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_fetch_by_variant_and_error_messages(tmp_path):
    httpd, base = serve()
    try:
        r = fx.fetch(variant="e-vrptw", base_url=base, dest=tmp_path / "v", log=lambda *a: None)
        assert r["datasets"] == 1 and r["files"] == 92
        try:
            fx.fetch(["EVRP-999"], base_url=base, dest=tmp_path / "x")
            assert False, "should have raised"
        except fx.FetchError as e:
            assert "nothing matches" in str(e) and "EVRP-001" in str(e)
        try:
            fx.fetch(["EVRP-001"], base_url="http://127.0.0.1:9", dest=tmp_path / "y")
            assert False, "should have raised"
        except fx.FetchError as e:
            assert "cannot reach" in str(e)
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_cli_fetch_and_exit_codes(tmp_path, capsys):
    httpd, base = serve()
    try:
        assert cli(["fetch", "EVRP-001", "--base-url", base, "--dest", str(tmp_path / "c")]) == 0
        assert "17 file(s)" in capsys.readouterr().out
        assert cli(["fetch", "EVRP-404", "--base-url", base, "--dest", str(tmp_path / "c")]) == 2
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_data_folder_resolution_order(tmp_path):
    old = {k: os.environ.pop(k, None) for k in ("EVRP_ROOT", "EVRP_DATA_HOME")}
    try:
        os.environ["EVRP_DATA_HOME"] = str(tmp_path / "cache")
        assert cache_dir() == (tmp_path / "cache").resolve()
        assert repo_root(tmp_path / "explicit") == (tmp_path / "explicit").resolve()      # explicit wins
        os.environ["EVRP_ROOT"] = str(tmp_path / "env")
        assert repo_root() == (tmp_path / "env").resolve()                                # then $EVRP_ROOT
    finally:
        for k, v in old.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
