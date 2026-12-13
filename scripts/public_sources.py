#!/usr/bin/env python3
"""Download public benchmark sources listed in acquisition/public_sources.json into data/raw/<folder>/.

    python scripts/public_sources.py list
    python scripts/public_sources.py download --source PUB-003,PUB-004 [--max-file-mb 10]
    python scripts/public_sources.py download --all            # every source marked verified

Adapters: ``zenodo``, ``mendeley``, ``dryad`` (public records of those hosts), ``page_files`` (every file or zip linked from a page), ``s3_public`` (public S3 bucket, size-capped), ``cvrplib_site`` (CVRPLIB site, instance by id), ``manual`` (listed in the index only, never downloaded),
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
import signal
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path

ROOT = Path(os.environ.get("EVRP_ROOT") or Path(__file__).resolve().parents[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import acquire_dataset as acq  # noqa: E402
import runlog  # noqa: E402
from evrp_bench import storage as st  # noqa: E402

CONFIG = Path("acquisition") / "public_sources.json"
LOG = runlog.RunLog()                                       # replaced by cmd_download with the run's log (events file, debug folder)
SKIP_NAMES = {".gitignore", ".gitattributes"}


def load_sources(root=None) -> list:
    return json.loads(((root or ROOT) / CONFIG).read_text())["sources"]


def quote_url(url: str) -> str:
    """Percent-encode spaces and non-ASCII characters in a link taken from a page ('mmdp instances.zip' is a real file name)."""
    parts = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(parts.path, safe="/%:@~+,;=&!$'()*-._")
    query = urllib.parse.quote(parts.query, safe="=&%:@~+,;/?!$'()*-._")
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, path, query, parts.fragment))


ARCHIVE_RE = re.compile(r"\.(zip|tar\.gz|tgz|tar\.xz|txz|tar\.bz2|tbz2|tar\.lzma|tar)$", re.I)
JUNK_NAMES = {"desktop.ini", "thumbs.db", ".ds_store"}


def is_junk(rel: Path) -> bool:
    return rel.name.lower() in JUNK_NAMES or "__MACOSX" in rel.parts


def _extract_rar(rar: Path) -> bool:
    """RAR and 7z archives need an external tool (7z, 7za or bsdtar); without one the archive is kept and a warning says so."""
    tool = shutil.which("7z") or shutil.which("7za") or shutil.which("bsdtar")
    if not tool:
        LOG.warn(f"{rar.name}: no 7z or bsdtar on this machine, the archive is kept as it is", title="rar not extracted")
        return False
    dest = rar.parent / re.sub(r"\.(rar|7z)$", "", rar.name, flags=re.I)
    dest.mkdir(parents=True, exist_ok=True)
    cmd = [tool, "x", "-y", f"-o{dest}", str(rar)] if Path(tool).name.startswith("7z") else [tool, "-xf", str(rar), "-C", str(dest)]
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if done.returncode:
        LOG.warn(f"{rar.name}: extraction failed ({(done.stderr or done.stdout)[-200:].strip()}); archive kept", title="rar not extracted")
        shutil.rmtree(dest, ignore_errors=True)
        return False
    rar.unlink()
    LOG.info(f"extracted {rar.name} with {Path(tool).name}: {sum(1 for f in dest.rglob('*') if f.is_file())} files")
    return True


def tidy_folder(folder: Path, extract_rar: bool = True) -> dict:
    """Remove what extraction leaves behind: '<archive>.extracted' markers, the archive itself once its '<name>_contents' folder exists (that
    folder is renamed to '<name>'), junk files (desktop.ini, Thumbs.db, .DS_Store, __MACOSX) and, with a tool available, RAR/7z archives are
    extracted. Safe to run again and again."""
    done = {"markers": 0, "archives": 0, "junk": 0, "rar": 0}
    for m in sorted(folder.rglob("*.extracted")):
        arch = m.with_name(m.name[: -len(".extracted")])
        contents = arch.parent / (ARCHIVE_RE.sub("", arch.name) + "_contents")
        if contents.is_dir() and any(contents.rglob("*")):
            m.unlink()
            done["markers"] += 1
            if arch.exists():
                arch.unlink()
                done["archives"] += 1
            final = contents.with_name(contents.name[: -len("_contents")])
            if not final.exists():
                contents.rename(final)
                only = list(final.iterdir())
                if len(only) == 1 and only[0].is_dir() and only[0].name == final.name:      # 'X/X/files' -> 'X/files'
                    for child in list(only[0].iterdir()):
                        child.rename(final / child.name)
                    only[0].rmdir()
    for f in [f for f in folder.rglob("*") if f.is_file() and is_junk(f.relative_to(folder))]:
        f.unlink()
        done["junk"] += 1
    for d in [d for d in folder.rglob("__MACOSX") if d.is_dir()]:
        shutil.rmtree(d, ignore_errors=True)
    if extract_rar:
        for r in sorted(f for f in folder.rglob("*") if f.is_file() and f.suffix.lower() in (".rar", ".7z")):
            done["rar"] += int(_extract_rar(r))
    return done


def _fetch_url(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    info = acq.save_url(quote_url(url), dest)
    return Path(info["path"]) if isinstance(info, dict) and "path" in info else dest


def adapter_vrplib(src, stage: Path):
    import vrplib                                                 # pip install vrplib
    names = list(vrplib.list_names(vrp_type=src["vrp_type"]))
    LOG.info(f"vrplib {getattr(vrplib, '__version__', '?')}: {len(names)} {src['vrp_type']} instance names; first {names[:3]}")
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
        t0 = time.monotonic()
        LOG.info(f"git clone --depth 1 {src['repo']}")
        subprocess.run(["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", src["repo"], str(work / "r")],
                       check=True, capture_output=True, text=True)
        head = subprocess.run(["git", "-C", str(work / "r"), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        LOG.info(f"cloned in {time.monotonic() - t0:.1f}s, commit {head[:12]}")
        LOG.event("git_clone", repo=src["repo"], commit=head, seconds=round(time.monotonic() - t0, 1))
        whole = src.get("path", ".") in ("", ".")                       # "." = the whole repository (use include_ext to keep only data files)
        subprocess.run(["git", "-C", str(work / "r"), "sparse-checkout", "disable" if whole else "set"] + ([] if whole else [src["path"]]),
                       check=True, capture_output=True, text=True)
        base = work / "r" / ("" if whole else src["path"])
        if not base.is_dir():
            raise acq.AcquisitionError(f"path {src['path']!r} not found in {src['repo']}")
        exts = tuple(e.lower() for e in src.get("include_ext", []))
        everything = [p for p in base.rglob("*") if p.is_file() and ".git" not in p.relative_to(base).parts]
        wanted = [p for p in everything if not exts or p.name.lower().endswith(exts)]
        LOG.info(f"repository holds {len(everything)} files; {len(wanted)} match {list(exts) or 'any extension'}")
        LOG.event("git_filter", total=len(everything), kept=len(wanted), extensions=list(exts))
        n = 0
        for f in sorted(wanted):
            target = stage / f.relative_to(base)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)
            n += 1
        return n
    finally:
        shutil.rmtree(work, ignore_errors=True)


def adapter_files(src, stage: Path):
    urls = src.get("urls") or [src["url_template"].format(n=n) for n in range(src["range"][0], src["range"][1] + 1)]
    LOG.info(f"{len(urls)} file(s) to fetch, first {urls[0]}")
    for u in urls:
        _fetch_url(u, stage / urllib.parse.urlparse(u).path.rsplit("/", 1)[-1])
    return len(urls)


def _unpack_archives(stage: Path, label: str) -> int:
    """Extract every archive in <stage>/_archives (safe extraction), move the content up into <stage>, drop the archives."""
    acq.extract_archives(stage / "_archives")
    LOG.info(f"extracted {label}: {sum(1 for f in (stage / '_archives').rglob('*') if f.is_file())} files incl. the archive itself")
    for d in sorted((stage / "_archives").iterdir()):
        if d.is_dir():
            for f in d.rglob("*"):
                if f.is_file():
                    t = stage / f.relative_to(d)
                    t.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(f), str(t))
    shutil.rmtree(stage / "_archives", ignore_errors=True)
    return sum(1 for f in stage.rglob("*") if f.is_file())


def adapter_zip(src, stage: Path):
    name = urllib.parse.urlparse(src["url"]).path.rsplit("/", 1)[-1] or "download.zip"
    _fetch_url(src["url"], stage / "_archives" / name)
    return _unpack_archives(stage, name)


def _json(url: str, timeout: int = 60):
    return json.loads(acq.request(url, timeout=timeout, max_bytes=20 * 1024 * 1024).decode("utf-8", "replace"))


def adapter_zenodo(src, stage: Path):
    """All files of a Zenodo record (public records need no account): the record's metadata is read through the API, then every file
    (or those matching ``pattern``) is downloaded; zip files are extracted. Refuses above ``max_total_mb`` (default 1500)."""
    rec = str(src["record"])
    base = src.get("base", "https://zenodo.org").rstrip("/")
    meta = _json(f"{base}/api/records/{rec}")
    files = meta.get("files") or []
    title = ((meta.get("metadata") or {}).get("title") or "?")
    total = sum(int(f.get("size") or 0) for f in files)
    LOG.info(f"zenodo record {rec}: {title[:80]!r}, {len(files)} file(s), {total / 1048576:.1f} MB, doi {meta.get('doi') or (meta.get('metadata') or {}).get('doi')}")
    LOG.event("zenodo_record", record=rec, title=title, files=[{"key": f.get("key"), "size": f.get("size"), "checksum": f.get("checksum")} for f in files])
    if total > float(src.get("max_total_mb", 1500)) * 1048576:
        raise acq.AcquisitionError(f"zenodo record {rec} holds {total / 1048576:.0f} MB, above max_total_mb={src.get('max_total_mb', 1500)}: raise it on purpose")
    pat = re.compile(src["pattern"], re.I) if src.get("pattern") else None
    chosen = [f for f in files if not pat or pat.search(f.get("key") or "")]
    if not chosen:
        raise acq.AcquisitionError(f"zenodo record {rec} has no file matching {src.get('pattern')!r} (files: {[f.get('key') for f in files][:10]})")
    has_zip = False
    for f in chosen:
        key = f.get("key") or f.get("filename")
        url = (f.get("links") or {}).get("self") or f"{base}/api/records/{rec}/files/{urllib.parse.quote(key)}/content"
        is_zip = key.lower().endswith(".zip") and src.get("extract", True)
        has_zip = has_zip or is_zip
        _fetch_url(url, stage / ("_archives" if is_zip else "") / key)
        time.sleep(float(src.get("delay", 0.2)))
    return _unpack_archives(stage, f"zenodo {rec}") if has_zip else sum(1 for f in stage.rglob("*") if f.is_file())


def adapter_mendeley(src, stage: Path):
    """A public Mendeley Data dataset, tried in two ways (both unauthenticated; the log says which one worked):
    1. the dataset as one zip (``public-api/zip/<id>/download/<version>``); 2. the file list (``public-api/datasets/<id>/files``) and each file."""
    ds, ver = src["dataset"], str(src.get("version", 1))
    base = src.get("base", "https://data.mendeley.com").rstrip("/")
    problems = []
    zip_url = f"{base}/public-api/zip/{ds}/download/{ver}"
    LOG.info(f"mendeley {ds} v{ver}: strategy 1, whole dataset as zip: {zip_url}")
    try:
        _fetch_url(zip_url, stage / "_archives" / f"{ds}-v{ver}.zip")
        return _unpack_archives(stage, f"mendeley {ds}")
    except Exception as e:  # noqa: BLE001  (the next strategy may work)
        problems.append(f"zip: {type(e).__name__}: {str(e)[:160]}")
        LOG.warn(f"strategy 1 failed: {problems[-1]}", title=f"{src['id']} mendeley zip")
        shutil.rmtree(stage / "_archives", ignore_errors=True)
    list_url = f"{base}/public-api/datasets/{ds}/files?folder_id=root&version={ver}"
    LOG.info(f"mendeley {ds} v{ver}: strategy 2, file list: {list_url}")
    try:
        items = _json(list_url)
        items = items if isinstance(items, list) else (items.get("files") or items.get("items") or [])
        LOG.event("mendeley_files", dataset=ds, files=[{"name": i.get("filename") or i.get("name"), "id": i.get("id")} for i in items][:200])
        if not items:
            raise acq.AcquisitionError("the file list is empty")
        for it in items:
            name = it.get("filename") or it.get("name") or it["id"]
            url = (it.get("content_details") or {}).get("download_url") or f"{base}/public-files/datasets/{ds}/files/{it['id']}/file_downloaded"
            _fetch_url(url, stage / "_archives" / name if name.lower().endswith(".zip") else stage / name)
            time.sleep(float(src.get("delay", 0.2)))
        return _unpack_archives(stage, f"mendeley {ds}") if (stage / "_archives").exists() else sum(1 for f in stage.rglob("*") if f.is_file())
    except Exception as e:  # noqa: BLE001
        problems.append(f"file list: {type(e).__name__}: {str(e)[:160]}")
    raise acq.AcquisitionError("mendeley: every strategy failed - " + " | ".join(problems))


def adapter_dryad(src, stage: Path):
    """A public Dryad dataset as one zip through the Dryad API (``/api/v2/datasets/doi:<doi>/download``)."""
    url = src.get("base", "https://datadryad.org").rstrip("/") + "/api/v2/datasets/" + urllib.parse.quote("doi:" + src["doi"], safe="") + "/download"
    LOG.info(f"dryad {src['doi']}: {url}")
    _fetch_url(url, stage / "_archives" / "dryad.zip")
    return _unpack_archives(stage, f"dryad {src['doi']}")


def adapter_page_links(src, stage: Path):
    page = acq.request(src["page"], timeout=60, max_bytes=5 * 1024 * 1024).decode("utf-8", "replace")
    p = acq.AnchorParser()
    p.feed(page)
    want = src["link_text"].lower()
    hit = next((urllib.parse.urljoin(src["page"], h) for h, t in p.links if h and want in (t or "").lower()), None)
    LOG.info(f"page {src['page']}: {len(p.links)} links; link text {src['link_text']!r} -> {hit or 'NOT FOUND'}")
    LOG.event("page_links", page=src["page"], anchors=len(p.links), wanted=src["link_text"], hit=hit, sample=[[h, t] for h, t in p.links[:40]])
    if not hit:
        LOG.save_debug("page.html", page)
        raise acq.AcquisitionError(f"no link with text {src['link_text']!r} on {src['page']}")
    return adapter_zip({"url": hit}, stage)


class SourceTimeout(BaseException):
    """Raised inside an adapter when its time limit is over. A BaseException on purpose: adapters contain broad ``except Exception``
    blocks (a missing id is normal) that would otherwise swallow it and keep going."""


class time_limit:
    """Wall-clock limit for a block of code (Unix, main thread; elsewhere it does nothing). Also interrupts blocking network reads and
    subprocesses (``git clone``, ``aws s3 sync``), which are killed by ``subprocess.run`` when the exception passes through."""

    def __init__(self, seconds: float):
        self.seconds = seconds
        self.active = False

    def _raise(self, signum, frame):
        raise SourceTimeout(f"timed out after {self.seconds / 60:.1f} min")

    def __enter__(self):
        self.active = self.seconds > 0 and hasattr(signal, "setitimer") and threading.current_thread() is threading.main_thread()
        if self.active:
            self.previous = signal.signal(signal.SIGALRM, self._raise)
            signal.setitimer(signal.ITIMER_REAL, self.seconds)
        return self

    def __exit__(self, *exc):
        if self.active:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, self.previous)
        return False


def log(msg: str) -> None:
    LOG.info(msg)


def adapter_page_files(src, stage: Path):
    """Download every file linked from a page whose path matches ``pattern`` (a regular expression), for pages that list many files or
    archives (SINTEF TOP, TSPLIB directory listings, OR-Library). Zip archives are extracted unless ``extract`` is false;
    ``max_files`` limits how many links are followed."""
    page = src["page"]
    html = acq.request(page, timeout=60, max_bytes=5 * 1024 * 1024).decode("utf-8", "replace")
    parser = acq.AnchorParser()
    parser.feed(html)
    pat = re.compile(src["pattern"], re.I)
    skip = re.compile(src["exclude"], re.I) if src.get("exclude") else None
    urls = []
    for href, _text in parser.links:
        if not href:
            continue
        u = urllib.parse.urljoin(page, href).split("#")[0]
        path = urllib.parse.urlparse(u).path
        if pat.search(path) and not (skip and skip.search(path)) and u not in urls:
            urls.append(u)
    urls = urls[: int(src.get("max_files", 5000))]
    LOG.info(f"page {page}: {len(parser.links)} links, {len(urls)} match {src['pattern']!r}; first: {urls[:3]}")
    LOG.event("page_links", page=page, anchors=len(parser.links), pattern=src["pattern"], matched=urls[:300], sample=[[h, t] for h, t in parser.links[:40]])
    if not urls:
        LOG.save_debug("page.html", html)
        raise acq.AcquisitionError(f"no link matching {src['pattern']!r} on {page}")
    archives = [u for u in urls if ARCHIVE_RE.search(urllib.parse.urlparse(u).path)] if src.get("extract", True) else []
    for u in urls:
        name = urllib.parse.unquote(urllib.parse.urlparse(u).path.rsplit("/", 1)[-1])
        if u in archives:
            sub = stage / ARCHIVE_RE.sub("", name) if len(archives) > 1 else stage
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
    LOG.info(f"aws {subprocess.run([aws, '--version'], capture_output=True, text=True).stdout.strip()[:60]}; measuring {uri}")
    ls = subprocess.run([aws, "s3", "ls", uri, "--recursive", "--summarize", "--no-sign-request"], capture_output=True, text=True)
    if ls.returncode:
        raise acq.AcquisitionError("aws s3 ls failed: " + (ls.stderr or ls.stdout)[-300:])
    m = re.search(r"Total Size:\s*(\d+)", ls.stdout)
    total = int(m.group(1)) if m else 0
    groups, biggest = {}, []
    depth = int(src.get("breakdown_depth", 3))
    for line in ls.stdout.splitlines():
        mm = re.match(r"\s*\S+\s+\S+\s+(\d+)\s+(.+)$", line)
        if mm:
            size, key = int(mm.group(1)), mm.group(2)
            parts = key.split("/")
            grp = "/".join(parts[: max(1, min(len(parts) - 1, depth))]) + "/"
            groups[grp] = groups.get(grp, 0) + size
            biggest.append((size, key))
    LOG.info(f"size by folder (depth {depth}):")
    for grp, size in sorted(groups.items(), key=lambda kv: -kv[1])[:25]:
        LOG.info(f"  {size / 1048576:>10,.1f} MB  {grp}")
    LOG.info("largest files: " + "; ".join(f"{k.rsplit('/', 1)[-1]} {sz / 1048576:,.0f} MB" for sz, k in sorted(biggest, reverse=True)[:8]))
    LOG.event("s3_breakdown", depth=depth, groups={g: v for g, v in sorted(groups.items(), key=lambda kv: -kv[1])[:60]},
              largest=[{"key": k, "bytes": sz} for sz, k in sorted(biggest, reverse=True)[:20]])
    objects = re.search(r"Total Objects:\s*(\d+)", ls.stdout)
    LOG.info(f"{uri}: {objects.group(1) if objects else '?'} objects, {total / 1048576:,.0f} MB (limit {float(src.get('max_total_mb', 1500)):,.0f} MB)")
    LOG.event("s3_size", uri=uri, objects=int(objects.group(1)) if objects else None, bytes=total)
    cap = float(src.get("max_total_mb", 1500)) * 1048576
    if total > cap:
        raise acq.AcquisitionError(f"{uri} holds {total / 1048576:.0f} MB, above max_total_mb={cap / 1048576:.0f}: raise max_total_mb or use a smaller prefix on purpose")
    cmd = [aws, "s3", "sync", uri, str(stage), "--no-sign-request", "--only-show-errors"]
    if src.get("include"):
        cmd += ["--exclude", "*"] + [a for pat in src["include"] for a in ("--include", pat)]
    t0 = time.monotonic()
    LOG.info("aws s3 sync started: " + " ".join(cmd[3:7]))
    done = subprocess.run(cmd, capture_output=True, text=True)
    LOG.info(f"aws s3 sync finished in {time.monotonic() - t0:.0f}s (exit {done.returncode})")
    if done.returncode:
        raise acq.AcquisitionError("aws s3 sync failed: " + (done.stderr or done.stdout)[-300:])
    return sum(1 for f in stage.rglob("*") if f.is_file())


def looks_like_instance(text: str) -> bool:
    """True for a routing instance in VRPLIB / TSPLIB style text, False for an HTML page or an empty answer."""
    head = text[:4000]
    if not head.strip() or head.lstrip().startswith("<") or "<html" in head.lower():
        return False
    return bool(re.search(r"^\s*(DIMENSION|CAPACITY|NODE_COORD_SECTION|EDGE_WEIGHT_TYPE|TYPE)\b", head, re.I | re.M))


def adapter_cvrplib_site(src, stage: Path):
    """CVRPLIB (PUC-Rio) by instance id: <base>/instance/<id> (.vrp text) and <base>/bks/<id> (.sol). The file name comes from the
    ``NAME`` line of the instance. Stops after ``max_miss`` consecutive ids that do not exist. The URL scheme was reported by a
    third party (a GitHub issue, 2026-10) and is NOT yet confirmed by a live run: check the first run's report."""
    base = src.get("base", "https://galgos.inf.puc-rio.br/cvrplib/index.php/en/download").rstrip("/")
    lo, hi = src.get("id_range", [1, 2000])
    max_miss, misses, n = int(src.get("max_miss", 25)), 0, 0
    stats = {"scanned": 0, "html_or_empty": 0, "errors": 0}
    LOG.info(f"cvrplib_site: ids {lo}..{hi}, base {base}, stops after {max_miss} misses in a row")
    for i in range(lo, hi + 1):
        stats["scanned"] += 1
        try:
            data = acq.request(f"{base}/instance/{i}", timeout=20, max_bytes=20 * 1024 * 1024)
            text = data.decode("utf-8", "replace")
            ok = looks_like_instance(text)                    # a site that answers 200 with an HTML page for unknown ids is a miss too
            if not ok:
                stats["html_or_empty"] += 1
        except Exception:  # noqa: BLE001  (a missing id is normal; the loop stops after max_miss in a row)
            ok = False
            stats["errors"] += 1
        if not ok:
            misses += 1
            if misses >= max_miss:
                LOG.info(f"cvrplib_site: stopped at id {i} after {misses} misses in a row")
                break
            continue
        misses = 0
        if n and n % 100 == 0:
            log(f"  cvrplib_site: {n} instances so far (id {i})")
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
    LOG.info(f"cvrplib_site: {n} instances; scanned {stats['scanned']} ids ({stats['html_or_empty']} HTML or empty answers, {stats['errors']} errors)")
    LOG.event("cvrplib_site", instances=n, **stats)
    if not n:
        raise acq.AcquisitionError(f"no instance found at {base}/instance/<id> for ids {lo}..{hi} ({stats['html_or_empty']} HTML or empty answers, {stats['errors']} errors)")
    return n


def adapter_manual(src, stage: Path):
    raise acq.AcquisitionError("listed only: " + (src.get("note") or "no automatic download for this source") + " - see " + src.get("source_url", ""))


ADAPTERS = {"vrplib": adapter_vrplib, "git": adapter_git, "files": adapter_files, "zip": adapter_zip, "page_links": adapter_page_links,
            "cvrplib_site": adapter_cvrplib_site, "page_files": adapter_page_files, "s3_public": adapter_s3_public, "zenodo": adapter_zenodo, "mendeley": adapter_mendeley, "dryad": adapter_dryad, "manual": adapter_manual}


class HttpTrace:
    """Wraps acq.request and acq.save_url for the length of a run: every call is logged (all of them to the events file, failures and the
    first ones to the console) and counted per source. HTML answers are kept as evidence (first three per source)."""

    def __init__(self):
        self.orig_request, self.orig_save = acq.request, acq.save_url
        self.reset()

    def reset(self):
        self.requests = self.failures = self.downloads = self.bytes = 0
        self.seconds = 0.0
        self.status = {}
        self.last_failed_url = None
        self.html_saved = 0

    def install(self):
        acq.request, acq.save_url = self._request, self._save

    def uninstall(self):
        acq.request, acq.save_url = self.orig_request, self.orig_save

    def stats(self) -> dict:
        return {"requests": self.requests, "failures": self.failures, "downloads": self.downloads, "bytes": self.bytes,
                "seconds": round(self.seconds, 1), "status": dict(self.status)}

    def _failed(self, kind, url, dt, exc):
        self.failures += 1
        self.seconds += dt
        self.last_failed_url = url
        m = re.search(r"HTTP(?: Error)? (\d{3})", str(exc))
        code = m.group(1) if m else type(exc).__name__
        self.status[code] = self.status.get(code, 0) + 1
        LOG.event("http", method="GET", via=kind, url=url, ok=False, seconds=round(dt, 2), error=f"{type(exc).__name__}: {exc}")
        LOG.info(f"GET {url} -> FAILED in {dt:.1f}s: {type(exc).__name__}: {str(exc)[:240]}")

    def _request(self, url, *a, **kw):
        url = quote_url(url)
        n = self.requests = self.requests + 1
        t = time.monotonic()
        try:
            data = self.orig_request(url, *a, **kw)
        except Exception as exc:  # noqa: BLE001  (logged, then raised again unchanged)
            self._failed("request", url, time.monotonic() - t, exc)
            raise
        except BaseException:                                 # a time limit or Ctrl-C: record where it was, never swallow it
            LOG.event("http", method="GET", via="request", url=url, ok=False, interrupted=True, seconds=round(time.monotonic() - t, 2))
            LOG.info(f"GET {url} -> interrupted after {time.monotonic() - t:.0f}s")
            raise
        dt = time.monotonic() - t
        self.bytes += len(data)
        self.seconds += dt
        self.status["200"] = self.status.get("200", 0) + 1
        head = data[:2000].lower()
        html = head.lstrip().startswith((b"<!doctype", b"<html")) or b"<html" in head
        LOG.event("http", method="GET", via="request", url=url, ok=True, bytes=len(data), seconds=round(dt, 2), html=html)
        if n <= 10 or n % 50 == 0 or dt > 5:
            LOG.info(f"GET {url} -> {len(data):,} bytes in {dt:.1f}s" + (" (HTML page)" if html else "") + (f"   [request {n}]" if n > 10 else ""))
        if html and self.html_saved < 3:
            self.html_saved += 1
            LOG.save_debug(f"response-{n}.html", data)
        return data

    def _save(self, url, target, **kw):
        url = quote_url(url)
        n = self.downloads = self.downloads + 1
        t = time.monotonic()
        try:
            info = self.orig_save(url, target, **kw)
        except Exception as exc:  # noqa: BLE001
            self._failed("download", url, time.monotonic() - t, exc)
            raise
        except BaseException:
            LOG.event("http", method="GET", via="download", url=url, ok=False, interrupted=True, seconds=round(time.monotonic() - t, 2))
            LOG.info(f"download {url} -> interrupted after {time.monotonic() - t:.0f}s")
            raise
        dt = max(time.monotonic() - t, 1e-6)
        self.bytes += info["bytes"]
        self.seconds += dt
        self.status["200"] = self.status.get("200", 0) + 1
        LOG.event("http", method="GET", via="download", url=url, ok=True, bytes=info["bytes"], seconds=round(dt, 2), sha256=info["sha256"], target=str(target))
        if n <= 15 or n % 10 == 0 or dt > 5:
            LOG.info(f"download {url} -> {Path(target).name} {info['bytes'] / 1048576:.2f} MB in {dt:.1f}s ({info['bytes'] / 1048576 / dt:.1f} MB/s) sha256 {info['sha256'][:12]}"
                     + (f"   [download {n}]" if n > 15 else ""))
        return info


TRACE = HttpTrace()


def diagnose(url: str) -> dict:
    """One extra, small request to the URL that failed, to see what the server really says (status, redirects, type, first bytes)."""
    import urllib.error
    import urllib.request
    out = {"url": url}
    try:
        req = urllib.request.Request(quote_url(url), headers={"User-Agent": acq.USER_AGENT, "Range": "bytes=0-511"})
        with urllib.request.urlopen(req, timeout=15) as r:
            out.update(status=r.status, final_url=r.geturl(), content_type=r.headers.get("Content-Type"), content_length=r.headers.get("Content-Length"),
                       server=r.headers.get("Server"), body_start=r.read(400).decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        out.update(status=e.code, final_url=e.geturl(), content_type=e.headers.get("Content-Type"), server=e.headers.get("Server"),
                   location=e.headers.get("Location"), body_start=(e.read(400) or b"").decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def hint_for(error: str) -> str:
    """A plain next step for the usual failures, so the report says what to do and not only what happened."""
    e = (error or "").lower().replace("http error ", "http ")      # urllib says "HTTP Error 404", acquire_dataset says "HTTP 404"
    rules = [("timed out", "slow or hanging source: run it alone, raise time_limit_min, and read its last lines in the events file"),
             ("http 404", "link not found: the address changed or the pattern is wrong; open source_url in a browser and update the config"),
             ("http 401", "access refused: the site wants a login or token; fetch by hand and set the adapter to manual"),
             ("http 403", "access refused: the site blocks automated clients or needs a login; fetch by hand and set the adapter to manual"),
             ("http 429", "rate limited: raise delay in the source config or run it alone"),
             ("no link matching", "the page has no link matching the pattern: open public-debug/<id>/page.html and fix pattern or page"),
             ("no link with text", "the page has no link with that text: open public-debug/<id>/page.html and fix link_text"),
             ("no instance found", "the site answered, but not with instances: the URL scheme is probably wrong (see public-debug/<id>)"),
             ("network error", "network or DNS problem, or the host is down: retry later, then check the address"),
             ("aws cli", "the AWS CLI is missing on this machine"),
             ("above max_total_mb", "the source is larger than max_total_mb: raise the limit on purpose, or use a smaller prefix"),
             ("no files were stored", "the adapter ran but produced no files: check the filter (pattern, include_ext) and the events file"),
             ("no module named", "a Python package is missing: add it to the workflow's install step"),
             ("listed only", "listed-only source: download by hand")]
    return next((h for key, h in rules if key in e), "")


def environment_report() -> dict:
    """Everything about the machine and the checkout that is needed to reproduce or explain a run (no secrets)."""
    import platform

    def run(*cmd):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=15, cwd=ROOT)
            text = (r.stdout if r.returncode == 0 else "").strip() or (r.stderr.strip() if cmd[0] == "aws" and r.returncode == 0 else "")
            return text.splitlines()[0] if text else ("n/a" if r.returncode else "")
        except Exception as e:  # noqa: BLE001
            return f"unavailable ({type(e).__name__})"
    usage = shutil.disk_usage(ROOT)
    mem = ""
    try:
        mem = next(l for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemTotal")).split(":")[1].strip()
    except Exception:  # noqa: BLE001
        pass
    raw = ROOT / "data" / "raw"
    folders = sorted(p for p in raw.iterdir() if p.is_dir()) if raw.is_dir() else []
    nfiles = nbytes = 0
    for dirpath, _d, names in os.walk(raw):
        for n in names:
            nfiles += 1
            try:
                nbytes += os.path.getsize(os.path.join(dirpath, n))
            except OSError:
                pass
    keys = ["GITHUB_RUN_ID", "GITHUB_RUN_NUMBER", "GITHUB_RUN_ATTEMPT", "GITHUB_WORKFLOW", "GITHUB_EVENT_NAME", "GITHUB_ACTOR", "GITHUB_REF_NAME",
            "GITHUB_SHA", "GITHUB_REPOSITORY", "RUNNER_OS", "RUNNER_ARCH", "RUNNER_NAME", "ImageOS", "ImageVersion", "SOURCES", "MAX_FILE_MB", "SOURCE_MINUTES"]
    return {"version": (ROOT / "VERSION").read_text().strip() if (ROOT / "VERSION").exists() else "?",
            "commit": run("git", "rev-parse", "HEAD"), "commit_subject": run("git", "log", "-1", "--format=%s"), "branch": run("git", "rev-parse", "--abbrev-ref", "HEAD"),
            "uncommitted_changes": len([l for l in run_lines(["git", "status", "--porcelain"])]),
            "python": sys.version.split()[0], "platform": platform.platform(), "cpus": os.cpu_count(), "memory": mem,
            "disk_free_gb": round(usage.free / 1e9, 1), "disk_total_gb": round(usage.total / 1e9, 1),
            "git": run("git", "--version"), "aws_cli": run("aws", "--version"),
            "data_raw": {"folders": len(folders), "files": nfiles, "mb": round(nbytes / 1048576)},
            "github": {k: os.environ[k] for k in keys if os.environ.get(k)}}


def run_lines(cmd) -> list:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30, cwd=ROOT).stdout.splitlines()
    except Exception:  # noqa: BLE001
        return []


def describe(src) -> dict:
    """The settings of a source that matter for debugging (everything except the long citation text)."""
    keep = ["adapter", "variant", "verified", "folder", "page", "pattern", "link_text", "url", "urls", "url_template", "range", "repo", "path", "include_ext",
            "s3_uri", "include", "max_total_mb", "base", "id_range", "max_miss", "max_files", "extract", "delay", "time_limit_min", "source_url", "vrp_type"]
    return {k: src[k] for k in keep if k in src}


def store(src, args) -> dict:
    stage = Path(args.staging) / src["id"]
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    rec = {"id": src["id"], "name": src["name"], "variant": src["variant"], "folder": f"data/raw/{src['folder']}",
           "status": "failed", "files": 0, "skipped_large": [], "compressed": [], "config": describe(src),
           "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    LOG.tag = src["id"]
    TRACE.reset()
    t0 = time.monotonic()
    LOG.event("source_start", config=rec["config"])
    LOG.info(f"START {src['adapter']} - {src['name'][:90]}")
    LOG.info(f"config {json.dumps(rec['config'], default=str)[:600]}")
    phase = "download"
    try:
        remaining = (args.deadline - time.monotonic()) if getattr(args, "deadline", None) else float("inf")
        limit = min(float(src.get("time_limit_min", getattr(args, "source_minutes", 15))) * 60, remaining)
        LOG.info(f"time limit {limit / 60:.1f} min" + (" (cut by the run budget)" if limit < float(src.get("time_limit_min", getattr(args, "source_minutes", 15))) * 60 - 1 else ""))
        with time_limit(limit):
            ADAPTERS[src["adapter"]](src, stage)
        rec["download_seconds"] = round(time.monotonic() - t0, 1)
        phase = "store"
        tidied = tidy_folder(stage)
        if any(tidied.values()):
            LOG.info(f"tidied the download: {tidied['markers']} extraction markers and {tidied['archives']} extracted archives removed, {tidied['junk']} junk files removed, {tidied['rar']} rar/7z extracted")
        rec["tidy"] = tidied
        staged = [p for p in stage.rglob("*") if p.is_file() and p.name not in SKIP_NAMES]
        staged_bytes = sum(p.stat().st_size for p in staged)
        LOG.info(f"download phase done in {rec['download_seconds']}s: {len(staged)} files, {staged_bytes / 1048576:.1f} MB staged")
        max_file = int(args.max_file_mb * 1048576)
        dest = ROOT / "data" / "raw" / src["folder"]
        already = sum(1 for p in dest.rglob("*") if p.is_file()) if dest.is_dir() else 0
        if already:
            LOG.info(f"{rec['folder']} already holds {already} files; files with the same name are replaced")
        details, kept, stored_bytes, actions = [], 0, 0, {"copied": 0, "gzip": 0, "split": 0}
        for f in sorted(staged):
            rel = f.relative_to(stage)
            t = dest / rel
            written = st.store_file(f, t, max_file, int(args.part_mb * 1048576))   # large files: gzip / split, never skipped
            action = "copied" if written[0] == t else ("split" if len(written) > 1 or ".part" in written[0].name else "gzip")
            actions[action] += 1
            size = f.stat().st_size
            out_bytes = sum(w.stat().st_size for w in written)
            stored_bytes += out_bytes
            if action != "copied":
                rec["compressed"].append({"file": rel.as_posix(), "mb": round(size / 1048576, 1), "stored_as": [w.name for w in written]})
                LOG.info(f"large file {rel.as_posix()}: {size / 1048576:.1f} MB -> {action} {out_bytes / 1048576:.1f} MB in {len(written)} piece(s)")
            details.append({"path": rel.as_posix(), "bytes": size, "sha256": acq.sha256(f), "action": action, "stored_bytes": out_bytes})
            kept += 1
        if not kept:
            raise acq.AcquisitionError("no files were stored")
        biggest = sorted(details, key=lambda d: -d["bytes"])[:3]
        LOG.info(f"stored {kept} files in {rec['folder']}: {stored_bytes / 1048576:.1f} MB on disk ({actions['copied']} copied, {actions['gzip']} gzip, {actions['split']} split); "
                 f"largest: " + ", ".join(f"{d['path']} {d['bytes'] / 1048576:.1f} MB" for d in biggest))
        rec["status"], rec["files"], rec["stored_bytes"], rec["file_details"] = "stored", kept, stored_bytes, details[:5000]
        if len(details) > 5000:
            rec["file_details_truncated"] = len(details)
        LOG.event("source_stored", files=kept, stored_bytes=stored_bytes, actions=actions)
    except SourceTimeout as e:
        rec["error"] = f"SourceTimeout: {e}; nothing from this source was stored"
        LOG.error(f"TIMEOUT in the {phase} phase: {e}. Last HTTP failure: {TRACE.last_failed_url or 'none'}", title=f"{src['id']} timed out")
    except Exception as e:  # noqa: BLE001  (one source failing must not stop the others)
        import traceback
        rec["error"] = f"{type(e).__name__}: {e}"
        rec["traceback"] = traceback.format_exc()
        LOG.error(f"FAILED in the {phase} phase: {rec['error'][:300]}", title=f"{src['id']} failed")
        LOG.event("source_failed", phase=phase, error=rec["error"], traceback=rec["traceback"])
        LOG.save_debug("traceback.txt", rec["traceback"])
        if TRACE.last_failed_url:
            rec["diagnosis"] = diagnose(TRACE.last_failed_url)
            LOG.info(f"diagnosis of {TRACE.last_failed_url}: {json.dumps(rec['diagnosis'], default=str)[:500]}")
            LOG.event("diagnosis", **rec["diagnosis"])
            LOG.save_debug("diagnosis.json", json.dumps(rec["diagnosis"], indent=1, default=str))
    rec["seconds"] = round(time.monotonic() - t0, 1)
    rec["http"] = TRACE.stats()
    rec["hint"] = hint_for(rec.get("error", "")).replace("<id>", src["id"])
    rec["debug_files"] = list(LOG.debug_saved.get(src["id"], []))
    if rec["hint"]:
        LOG.info(f"hint: {rec['hint']}")
    LOG.info(f"END {rec['status']} in {rec['seconds']}s; HTTP {rec['http']['requests']} requests + {rec['http']['downloads']} downloads, "
             f"{rec['http']['failures']} failed, {rec['http']['bytes'] / 1048576:.1f} MB received")
    LOG.event("source_end", status=rec["status"], seconds=rec["seconds"], http=rec["http"], error=rec.get("error"))
    LOG.tag = ""
    return rec


def cmd_list(args):
    for s in load_sources():
        stored = (ROOT / "data" / "raw" / s["folder"]).is_dir()
        print(f"{s['id']}  {'verified  ' if s.get('verified') else 'unverified'}  {s['adapter']:10} {'stored' if stored else 'not stored':10} {s['name']}")
    return 0


def cmd_download(args):
    global LOG
    LOG = runlog.RunLog(events=getattr(args, "events", None), debug_dir=getattr(args, "debug_dir", None))
    sources = load_sources()
    wanted = {x.strip().upper() for x in (args.source or "").split(",") if x.strip()}
    unknown = sorted(wanted - {s["id"].upper() for s in sources})
    chosen = [s for s in sources if (s["id"].upper() in wanted) or (args.all and s.get("verified") and s["adapter"] != "manual") or (getattr(args, "try_all", False) and s["adapter"] != "manual")]
    with LOG.group("Run environment"):
        env = environment_report()
        LOG.info(f"evrp-benchmark-datasets {env['version']} at {env['commit'][:12]} ({env['branch']}): {env['commit_subject'][:80]}")
        LOG.info(f"python {env['python']} on {env['platform']}; {env['cpus']} CPUs, memory {env['memory'] or '?'}, disk free {env['disk_free_gb']} of {env['disk_total_gb']} GB")
        LOG.info(f"tools: {env['git']}; aws: {env['aws_cli'] or 'not installed'}")
        LOG.info(f"data/raw before the run: {env['data_raw']['folders']} folders, {env['data_raw']['files']:,} files, {env['data_raw']['mb']:,} MB; "
                 f"uncommitted changes in the checkout: {env['uncommitted_changes']}")
        if env["github"]:
            LOG.info("github: " + ", ".join(f"{k}={v}" for k, v in env["github"].items()))
        LOG.info(f"options: source={args.source!r} all={args.all} try_all={getattr(args, 'try_all', False)} max_file_mb={args.max_file_mb} part_mb={args.part_mb} "
                 f"source_minutes={getattr(args, 'source_minutes', 15)} budget_minutes={getattr(args, 'budget_minutes', 0)}")
        LOG.event("run_start", environment=env)
    if unknown:
        LOG.warn("unknown source id(s) ignored: " + ", ".join(unknown), title="unknown source id")
    if not chosen:
        LOG.error("nothing selected: use --source PUB-001,... or --all (verified sources only) or --try-all")
        return 2
    Path(args.staging).mkdir(parents=True, exist_ok=True)
    budget = float(getattr(args, "budget_minutes", 0) or 0)
    args.deadline = time.monotonic() + budget * 60 if budget > 0 else None
    with LOG.group(f"Selected sources ({len(chosen)})"):
        for s in chosen:
            folder = ROOT / "data" / "raw" / s["folder"]
            have = sum(1 for p in folder.rglob("*") if p.is_file()) if folder.is_dir() else 0
            LOG.info(f"{s['id']:8} {s['adapter']:12} {'verified  ' if s.get('verified') else 'unverified'} limit {s.get('time_limit_min', getattr(args, 'source_minutes', 15))} min; "
                     f"already stored: {have} files; {(s.get('page') or s.get('url') or s.get('repo') or s.get('s3_uri') or s.get('base') or s.get('url_template') or '')[:90]}")
    results = []
    TRACE.install()
    try:
        for i, s in enumerate(chosen, 1):
            LOG.tag = ""
            if args.deadline is not None and time.monotonic() >= args.deadline:
                results.append({"id": s["id"], "name": s["name"], "variant": s["variant"], "folder": f"data/raw/{s['folder']}", "status": "not attempted",
                                "files": 0, "skipped_large": [], "compressed": [], "seconds": 0, "http": {}, "config": describe(s),
                                "error": "time budget used up; run this source again on its own", "hint": "run it alone in the next run"})
                LOG.warn(f"[{i}/{len(chosen)}] {s['id']} not attempted (time budget used up)", title=f"{s['id']} not attempted")
                continue
            LOG.info(f"=== [{i}/{len(chosen)}] {s['id']} ===")
            with LOG.group(f"{s['id']} {s['name'][:80]}"):
                r = store(s, args)
            results.append(r)
            LOG.info(f"[{i}/{len(chosen)}] {s['id']} {r['status']} in {r['seconds']}s, {r['files']} files; run so far {LOG.elapsed() / 60:.1f} min")
            write_report(results, args, len(chosen))                  # after every source: a cancelled run still leaves a report and a results file
    finally:
        TRACE.uninstall()
    raw = ROOT / "data" / "raw"
    if raw.is_dir():
        legacy = {"markers": 0, "archives": 0, "junk": 0, "rar": 0}
        for d in sorted(p for p in raw.iterdir() if p.is_dir()):
            t = tidy_folder(d)
            if any(t.values()):
                LOG.info(f"tidied {d.name}: {t}")
            for k in legacy:
                legacy[k] += t[k]
        LOG.info(f"tidy of data/raw: {legacy}")
        LOG.event("tidy", **legacy)
    text = write_report(results, args, len(chosen), final=True)
    stored = [r for r in results if r["status"] == "stored"]
    LOG.info(f"RUN DONE in {LOG.elapsed() / 60:.1f} min: {len(stored)} stored, {sum(r['status'] == 'failed' for r in results)} failed, "
             f"{sum(r['status'] == 'not attempted' for r in results)} not attempted; {sum(r['files'] for r in stored):,} files, "
             f"{sum(r.get('stored_bytes', 0) for r in stored) / 1048576:,.1f} MB written to data/raw")
    LOG.event("run_end", stored=len(stored), failed=sum(r["status"] == "failed" for r in results), seconds=round(LOG.elapsed(), 1))
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(text)
    return 0 if stored else 1


def write_report(results, args, total, final=False) -> str:
    mb = lambda n: f"{n / 1048576:,.1f}"
    lines = ["# Public sources report", "", f"Stored: {sum(r['status'] == 'stored' for r in results)} of {len(results)} sources"
             + ("" if final or len(results) == total else f" (run still going or cut short: {len(results)} of {total} sources done)"), "",
             "| source | folder | status | files | MB on disk | seconds | HTTP (ok/failed) | note |", "|---|---|---|---:|---:|---:|---|---|"]
    for r in results:
        h = r.get("http") or {}
        calls = (h.get("requests", 0) + h.get("downloads", 0))
        note = r.get("error", "") or (f"{len(r['compressed'])} large file(s) stored compressed" if r["compressed"] else "")
        if r.get("hint"):
            note += f" - **next:** {r['hint']}"
        lines.append(f"| {r['id']} {r['name']} | {r['folder']} | {r['status']} | {r['files']} | {mb(r.get('stored_bytes', 0))} | {r.get('seconds', 0)} | "
                     f"{calls - h.get('failures', 0)}/{h.get('failures', 0)} | {note[:400].replace('|', '/')} |")
    failed = [r for r in results if r["status"] != "stored"]
    if failed:
        lines += ["", "## Where to look for each source that did not finish", ""]
        for r in failed:
            lines.append(f"- **{r['id']}** ({r['status']}): `grep '\\[{r['id']}\\]' runner-logs/public.log`, events `jq 'select(.source==\"{r['id']}\")' runner-logs/public-events.jsonl`"
                         + (f", evidence in `public-debug/{r['id']}/`" if r.get("debug_files") else "") + (f", server said: {r['diagnosis'].get('status', r['diagnosis'].get('error'))}" if r.get("diagnosis") else ""))
    text = "\n".join(lines) + "\n"
    Path(args.report).write_text(text)
    results_path = getattr(args, "results", None)
    if results_path:
        Path(results_path).write_text(json.dumps({"final": final, "sources": results}, indent=1, default=str) + "\n", encoding="utf-8")
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["list", "download"])
    ap.add_argument("--source", help="comma-separated ids, e.g. PUB-003,PUB-004")
    ap.add_argument("--all", action="store_true", help="every source marked verified")
    ap.add_argument("--try-all", dest="try_all", action="store_true", help="every source that can be downloaded automatically, verified or not (a failing source never stops the others)")
    ap.add_argument("--max-file-mb", type=float, default=50.0, help="store files larger than this gzip-compressed (nothing is skipped)")
    ap.add_argument("--part-mb", type=float, default=90.0, help="split a compressed file larger than this into parts")
    ap.add_argument("--source-minutes", type=float, default=15.0, help="stop a source after this many minutes (a source can set time_limit_min)")
    ap.add_argument("--budget-minutes", type=float, default=0.0, help="do not start new sources after this many minutes in total (0 = no budget)")
    ap.add_argument("--staging", default="acquisition-staging/public")
    ap.add_argument("--report", default="public-sources-report.md")
    ap.add_argument("--results", default="public-sources-results.json", help="machine-readable results of every source (timings, HTTP counts, file list with sha256, tracebacks)")
    ap.add_argument("--events", default="runner-logs/public-events.jsonl", help="one JSON line per event (every request, file and decision)")
    ap.add_argument("--debug-dir", dest="debug_dir", default="public-debug", help="evidence for failures (pages without a matching link, server answers, tracebacks)")
    args = ap.parse_args(argv)
    return {"list": cmd_list, "download": cmd_download}[args.mode](args)


if __name__ == "__main__":
    sys.exit(main())
