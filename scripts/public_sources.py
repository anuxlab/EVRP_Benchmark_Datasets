#!/usr/bin/env python3
"""Download public benchmark sources listed in acquisition/public_sources.json into data/raw/<folder>/.

    python scripts/public_sources.py list
    python scripts/public_sources.py download --source PUB-003,PUB-004 [--max-file-mb 10]
    python scripts/public_sources.py download --all            # every source marked verified

Adapters: ``page_files`` (every file or zip linked from a page), ``s3_public`` (public S3 bucket, size-capped), ``cvrplib_site`` (CVRPLIB site, instance by id), ``manual`` (listed in the index only, never downloaded),
``vrplib`` (CVRPLIB through the vrplib package; vrplib 1.3.0 still uses the old CVRPLIB host and fails with 404), ``git`` (one folder of a Git repository), ``files`` (numbered URLs),
``page_links`` (a link on a web page), ``zip`` (a direct archive URL). Files above --max-file-mb are stored gzip-compressed (and split above --part-mb): nothing is skipped.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import re
import tempfile
import time
import urllib.parse
from pathlib import Path

ROOT = Path(os.environ.get("EVRP_ROOT") or Path(__file__).resolve().parents[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import acquire_dataset as acq  # noqa: E402
from evrp_bench import storage as st  # noqa: E402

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
        whole = src.get("path", ".") in ("", ".")                       # "." = the whole repository (use include_ext to keep only data files)
        subprocess.run(["git", "-C", str(work / "r"), "sparse-checkout", "disable" if whole else "set"] + ([] if whole else [src["path"]]),
                       check=True, capture_output=True, text=True)
        base = work / "r" / ("" if whole else src["path"])
        if not base.is_dir():
            raise acq.AcquisitionError(f"path {src['path']!r} not found in {src['repo']}")
        exts = tuple(e.lower() for e in src.get("include_ext", []))
        n = 0
        for f in sorted(p for p in base.rglob("*") if p.is_file() and ".git" not in p.relative_to(base).parts
                        and (not exts or p.name.lower().endswith(exts))):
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


def adapter_page_files(src, stage: Path):
    """Download every file linked from a page whose path matches ``pattern`` (a regular expression), for pages that list many files or
    archives (SINTEF TOP, TSPLIB directory listings, OR-Library). Zip archives are extracted unless ``extract`` is false;
    ``max_files`` limits how many links are followed."""
    page = src["page"]
    html = acq.request(page, timeout=60, max_bytes=5 * 1024 * 1024).decode("utf-8", "replace")
    parser = acq.AnchorParser()
    parser.feed(html)
    pat = re.compile(src["pattern"], re.I)
    urls = []
    for href, _text in parser.links:
        if not href:
            continue
        u = urllib.parse.urljoin(page, href).split("#")[0]
        if pat.search(urllib.parse.urlparse(u).path) and u not in urls:
            urls.append(u)
    urls = urls[: int(src.get("max_files", 5000))]
    if not urls:
        raise acq.AcquisitionError(f"no link matching {src['pattern']!r} on {page}")
    archives = [u for u in urls if u.lower().endswith(".zip")] if src.get("extract", True) else []
    for u in urls:
        name = urllib.parse.urlparse(u).path.rsplit("/", 1)[-1]
        if u in archives:
            sub = stage / re.sub(r"\.zip$", "", name, flags=re.I) if len(archives) > 1 else stage
            sub.mkdir(parents=True, exist_ok=True)
            adapter_zip({"url": u}, sub)
        else:
            _fetch_url(u, stage / name)
        time.sleep(float(src.get("delay", 0.2)))
    return sum(1 for f in stage.rglob("*") if f.is_file())


def adapter_s3_public(src, stage: Path):
    """Public S3 bucket without an AWS account (``aws s3 sync --no-sign-request``; the AWS CLI is preinstalled on GitHub-hosted runners).
    The size is measured first and the download is refused above ``max_total_mb`` (default 1500), so the repository cannot be filled
    by accident; raise the limit or give a smaller ``s3_uri`` prefix on purpose. ``include`` limits the files (glob patterns)."""
    aws = shutil.which("aws")
    if not aws:
        raise acq.AcquisitionError("the AWS CLI is not installed on this machine")
    uri = src["s3_uri"]
    ls = subprocess.run([aws, "s3", "ls", uri, "--recursive", "--summarize", "--no-sign-request"], capture_output=True, text=True)
    if ls.returncode:
        raise acq.AcquisitionError("aws s3 ls failed: " + (ls.stderr or ls.stdout)[-300:])
    m = re.search(r"Total Size:\s*(\d+)", ls.stdout)
    total = int(m.group(1)) if m else 0
    cap = float(src.get("max_total_mb", 1500)) * 1048576
    if total > cap:
        raise acq.AcquisitionError(f"{uri} holds {total / 1048576:.0f} MB, above max_total_mb={cap / 1048576:.0f}: raise max_total_mb or use a smaller prefix on purpose")
    cmd = [aws, "s3", "sync", uri, str(stage), "--no-sign-request", "--only-show-errors"]
    if src.get("include"):
        cmd += ["--exclude", "*"] + [a for pat in src["include"] for a in ("--include", pat)]
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode:
        raise acq.AcquisitionError("aws s3 sync failed: " + (done.stderr or done.stdout)[-300:])
    return sum(1 for f in stage.rglob("*") if f.is_file())


def adapter_cvrplib_site(src, stage: Path):
    """CVRPLIB (PUC-Rio) by instance id: <base>/instance/<id> (.vrp text) and <base>/bks/<id> (.sol). The file name comes from the
    ``NAME`` line of the instance. Stops after ``max_miss`` consecutive ids that do not exist. The URL scheme was reported by a
    third party (a GitHub issue, 2026-10) and is NOT yet confirmed by a live run: check the first run's report."""
    base = src.get("base", "https://galgos.inf.puc-rio.br/cvrplib/index.php/en/download").rstrip("/")
    lo, hi = src.get("id_range", [1, 2000])
    max_miss, misses, n = int(src.get("max_miss", 25)), 0, 0
    for i in range(lo, hi + 1):
        try:
            data = acq.request(f"{base}/instance/{i}", timeout=60, max_bytes=20 * 1024 * 1024)
        except Exception:  # noqa: BLE001  (a missing id is normal; the loop stops after max_miss in a row)
            misses += 1
            if misses >= max_miss:
                break
            continue
        misses = 0
        text = data.decode("utf-8", "replace")
        m = re.search(r"(?im)^\s*NAME\s*:\s*([A-Za-z0-9_.\-]+)", text)
        name = m.group(1) if m else f"instance-{i}"
        (stage / f"{name}.vrp").write_bytes(data)
        n += 1
        if src.get("with_solutions"):
            try:
                (stage / f"{name}.sol").write_bytes(acq.request(f"{base}/bks/{i}", timeout=60, max_bytes=5 * 1024 * 1024))
            except Exception:  # noqa: BLE001  (not every instance has a published solution)
                pass
        time.sleep(float(src.get("delay", 0.2)))
    if not n:
        raise acq.AcquisitionError(f"no instance found at {base}/instance/<id> for ids {lo}..{hi}")
    return n


def adapter_manual(src, stage: Path):
    raise acq.AcquisitionError("listed only: " + (src.get("note") or "no automatic download for this source") + " - see " + src.get("source_url", ""))


ADAPTERS = {"vrplib": adapter_vrplib, "git": adapter_git, "files": adapter_files, "zip": adapter_zip, "page_links": adapter_page_links,
            "cvrplib_site": adapter_cvrplib_site, "page_files": adapter_page_files, "s3_public": adapter_s3_public, "manual": adapter_manual}


def store(src, args) -> dict:
    stage = Path(args.staging) / src["id"]
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    rec = {"id": src["id"], "name": src["name"], "variant": src["variant"], "folder": f"data/raw/{src['folder']}",
           "status": "failed", "files": 0, "skipped_large": [], "compressed": []}
    try:
        ADAPTERS[src["adapter"]](src, stage)
        max_file = int(args.max_file_mb * 1048576)
        dest = ROOT / "data" / "raw" / src["folder"]
        kept = 0
        for f in sorted(p for p in stage.rglob("*") if p.is_file() and p.name not in SKIP_NAMES):
            rel = f.relative_to(stage)
            t = dest / rel
            written = st.store_file(f, t, max_file, int(args.part_mb * 1048576))   # large files: gzip / split, never skipped
            if written[0] != t:
                rec["compressed"].append({"file": rel.as_posix(), "mb": round(f.stat().st_size / 1048576, 1), "stored_as": [w.name for w in written]})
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
    chosen = [s for s in sources if (s["id"].upper() in wanted) or (args.all and s.get("verified") and s["adapter"] != "manual") or (getattr(args, "try_all", False) and s["adapter"] != "manual")]
    if not chosen:
        print("nothing selected: use --source PUB-001,... or --all (verified sources only) or --try-all")
        return 2
    Path(args.staging).mkdir(parents=True, exist_ok=True)
    results = [store(s, args) for s in chosen]
    lines = ["# Public sources report", "", f"Stored: {sum(r['status'] == 'stored' for r in results)} of {len(results)} sources", "",
             "| source | folder | status | files | note |", "|---|---|---|---:|---|"]
    for r in results:
        note = r.get("error", "") or (f"{len(r['compressed'])} large file(s) stored compressed" if r["compressed"] else "")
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
    ap.add_argument("--try-all", dest="try_all", action="store_true", help="every source that can be downloaded automatically, verified or not (a failing source never stops the others)")
    ap.add_argument("--max-file-mb", type=float, default=50.0, help="store files larger than this gzip-compressed (nothing is skipped)")
    ap.add_argument("--part-mb", type=float, default=90.0, help="split a compressed file larger than this into parts")
    ap.add_argument("--staging", default="acquisition-staging/public")
    ap.add_argument("--report", default="public-sources-report.md")
    args = ap.parse_args(argv)
    return {"list": cmd_list, "download": cmd_download}[args.mode](args)


if __name__ == "__main__":
    sys.exit(main())
