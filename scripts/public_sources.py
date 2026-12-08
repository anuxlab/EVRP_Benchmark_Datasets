#!/usr/bin/env python3
"""Download public benchmark sources listed in acquisition/public_sources.json into data/raw/<folder>/.

    python scripts/public_sources.py list
    python scripts/public_sources.py download --source PUB-003,PUB-004 [--max-file-mb 10]
    python scripts/public_sources.py download --all            # every source marked verified

Adapters: ``vrplib`` (CVRPLIB through the vrplib package), ``git`` (one folder of a Git repository), ``files`` (numbered URLs),
``page_links`` (a link on a web page), ``zip`` (a direct archive URL). Files above --max-file-mb are skipped.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

ROOT = Path(os.environ.get("EVRP_ROOT") or Path(__file__).resolve().parents[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import acquire_dataset as acq  # noqa: E402

CONFIG = Path("acquisition") / "public_sources.json"
SKIP_NAMES = {".gitignore", ".gitattributes"}


def load_sources(root=None) -> list:
    return json.loads(((root or ROOT) / CONFIG).read_text())["sources"]


def _fetch_url(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    info = acq.save_url(url, dest)
    return Path(info["path"]) if isinstance(info, dict) and "path" in info else dest


def adapter_vrplib(src, stage: Path):
    import vrplib                                                 # pip install vrplib
    names = list(vrplib.list_names(vrp_type=src["vrp_type"]))
    for name in names:
        vrplib.download_instance(name, str(stage / f"{name}.{'vrp' if src['vrp_type'] == 'cvrp' else 'txt'}"))
        if src.get("with_solutions"):
            try:
                vrplib.download_solution(name, str(stage / f"{name}.sol"))
            except Exception:  # noqa: BLE001  (not every instance has a published solution)
                pass
    return len(names)


def adapter_git(src, stage: Path):
    work = Path(tempfile.mkdtemp())
    try:
        subprocess.run(["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", src["repo"], str(work / "r")],
                       check=True, capture_output=True, text=True)
        subprocess.run(["git", "-C", str(work / "r"), "sparse-checkout", "set", src["path"]], check=True, capture_output=True, text=True)
        base = work / "r" / src["path"]
        if not base.is_dir():
            raise acq.AcquisitionError(f"path {src['path']!r} not found in {src['repo']}")
        n = 0
        for f in sorted(p for p in base.rglob("*") if p.is_file()):
            target = stage / f.relative_to(base)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)
            n += 1
        return n
    finally:
        shutil.rmtree(work, ignore_errors=True)


def adapter_files(src, stage: Path):
    urls = src.get("urls") or [src["url_template"].format(n=n) for n in range(src["range"][0], src["range"][1] + 1)]
    for u in urls:
        _fetch_url(u, stage / urllib.parse.urlparse(u).path.rsplit("/", 1)[-1])
    return len(urls)


def adapter_zip(src, stage: Path):
    name = urllib.parse.urlparse(src["url"]).path.rsplit("/", 1)[-1] or "download.zip"
    _fetch_url(src["url"], stage / "_archives" / name)
    acq.extract_archives(stage / "_archives")
    for d in sorted((stage / "_archives").iterdir()):
        if d.is_dir():
            for f in d.rglob("*"):
                if f.is_file():
                    t = stage / f.relative_to(d)
                    t.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(f), str(t))
    shutil.rmtree(stage / "_archives", ignore_errors=True)
    return sum(1 for f in stage.rglob("*") if f.is_file())


def adapter_page_links(src, stage: Path):
    page = acq.request(src["page"], timeout=60, max_bytes=5 * 1024 * 1024).decode("utf-8", "replace")
    p = acq.AnchorParser()
    p.feed(page)
    want = src["link_text"].lower()
    hit = next((urllib.parse.urljoin(src["page"], h) for h, t in p.links if h and want in (t or "").lower()), None)
    if not hit:
        raise acq.AcquisitionError(f"no link with text {src['link_text']!r} on {src['page']}")
    return adapter_zip({"url": hit}, stage)


ADAPTERS = {"vrplib": adapter_vrplib, "git": adapter_git, "files": adapter_files, "zip": adapter_zip, "page_links": adapter_page_links}


def store(src, args) -> dict:
    stage = Path(args.staging) / src["id"]
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    rec = {"id": src["id"], "name": src["name"], "variant": src["variant"], "folder": f"data/raw/{src['folder']}",
           "status": "failed", "files": 0, "skipped_large": []}
    try:
        ADAPTERS[src["adapter"]](src, stage)
        max_file = int(args.max_file_mb * 1048576)
        dest = ROOT / "data" / "raw" / src["folder"]
        kept = 0
        for f in sorted(p for p in stage.rglob("*") if p.is_file() and p.name not in SKIP_NAMES):
            rel = f.relative_to(stage)
            if f.stat().st_size > max_file:
                rec["skipped_large"].append({"file": rel.as_posix(), "mb": round(f.stat().st_size / 1048576, 1)})
                continue
            t = dest / rel
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, t)
            kept += 1
        if not kept:
            raise acq.AcquisitionError("no files were stored")
        rec["status"], rec["files"] = "stored", kept
    except Exception as e:  # noqa: BLE001  (one source failing must not stop the others)
        rec["error"] = f"{type(e).__name__}: {e}"
    return rec


def cmd_list(args):
    for s in load_sources():
        stored = (ROOT / "data" / "raw" / s["folder"]).is_dir()
        print(f"{s['id']}  {'verified  ' if s.get('verified') else 'unverified'}  {s['adapter']:10} {'stored' if stored else 'not stored':10} {s['name']}")
    return 0


def cmd_download(args):
    sources = load_sources()
    wanted = {x.strip().upper() for x in (args.source or "").split(",") if x.strip()}
    chosen = [s for s in sources if (s["id"].upper() in wanted) or (args.all and s.get("verified"))]
    if not chosen:
        print("nothing selected: use --source PUB-001,... or --all (verified sources only)")
        return 2
    Path(args.staging).mkdir(parents=True, exist_ok=True)
    results = [store(s, args) for s in chosen]
    lines = ["# Public sources report", "", f"Stored: {sum(r['status'] == 'stored' for r in results)} of {len(results)} sources", "",
             "| source | folder | status | files | note |", "|---|---|---|---:|---|"]
    for r in results:
        note = r.get("error", "") or (f"{len(r['skipped_large'])} large file(s) skipped" if r["skipped_large"] else "")
        lines.append(f"| {r['id']} {r['name']} | {r['folder']} | {r['status']} | {r['files']} | {note[:120]} |")
    text = "\n".join(lines) + "\n"
    Path(args.report).write_text(text)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(text)
    return 0 if any(r["status"] == "stored" for r in results) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["list", "download"])
    ap.add_argument("--source", help="comma-separated ids, e.g. PUB-003,PUB-004")
    ap.add_argument("--all", action="store_true", help="every source marked verified")
    ap.add_argument("--max-file-mb", type=float, default=10.0)
    ap.add_argument("--staging", default="acquisition-staging/public")
    ap.add_argument("--report", default="public-sources-report.md")
    args = ap.parse_args(argv)
    return {"list": cmd_list, "download": cmd_download}[args.mode](args)


if __name__ == "__main__":
    sys.exit(main())
