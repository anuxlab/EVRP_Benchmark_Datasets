#!/usr/bin/env python3
"""Harvest VRP-REP into variant-organised local storage.

Modes
  discover   crawl VRP-REP, write data/vrprep/{catalogue,references}.json + discovery report (no data files)
  plan       show what `download` would fetch for the given filters
  download   fetch dataset archives, extract safely, validate, store under
             data/raw/vrp-rep/<VARIANT>/<vrprep-id>_<slug>/ with SOURCE.json provenance

Discovery strategy (first that yields dataset pages wins):
  1. static HTML of datasets.html (anchors to /datasets/item/<id>.html)
  2. --render      render the page with Playwright (for JavaScript-built lists)
  3. --enumerate Y1:Y2   probe /datasets/item/<year>-<NNNN>.html ids (stops after --max-miss misses per year)

Licence gate for `download` (default: verified-only): CC0 / public domain / CC BY / CC BY-SA are
committed-eligible; CC BY-NC* needs --allow-noncommercial; anything else stays in staging for review.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(os.environ.get("EVRP_ROOT") or Path(__file__).resolve().parents[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import acquire_dataset as acq  # noqa: E402  (reuses hardened request/save_url/safe_extract helpers)
from evrp_bench import vrprep as vr  # noqa: E402

DEFAULT_BASE = "https://www.vrp-rep.org"
ITEM_RE = re.compile(r"/(datasets|variants|references)/item/([^/?#]+?)(?:\.html)?(?:[?#].*)?$", re.I)
DOWNLOAD_RE = re.compile(r"/datasets/download/|\.(zip|tar|tgz|gz|xml|vrp|txt|dat)(\?|$)", re.I)
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"<>]+")
SAFE_CC = re.compile(r"\bCC0\b|public domain|\bCC[ -]BY(?![ -]N[CD])(?:[ -]SA)?\b|creative commons (?:attribution)(?![- ]non)", re.I)
NONCOMMERCIAL = re.compile(r"\bCC[ -]BY[ -]NC|non-?commercial", re.I)


class TextParser(HTMLParser):
    """Collect title, h1 and visible text."""
    def __init__(self):
        super().__init__()
        self.h1, self.title, self.text, self._tag, self._skip = "", "", [], None, 0

    def handle_starttag(self, tag, attrs):
        self._tag = tag.lower()
        if self._tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag.lower() in ("script", "style"):
            self._skip = max(0, self._skip - 1)
        self._tag = None

    def handle_data(self, data):
        if self._skip:
            return
        d = " ".join(data.split())
        if not d:
            return
        if self._tag == "h1" and not self.h1:
            self.h1 = d
        if self._tag == "title" and not self.title:
            self.title = d
        self.text.append(d)


def links(html: str, base: str):
    p = acq.AnchorParser()
    p.feed(html)
    return [(urllib.parse.urljoin(base, h), t) for h, t in p.links if h and not h.startswith(("#", "javascript:", "mailto:"))]


def kind_links(lks, kind):
    out = {}
    for url, text in lks:
        m = ITEM_RE.search(urllib.parse.urlparse(url).path)
        if m and m.group(1).lower() == kind:
            out.setdefault(m.group(2), (url, text))
    return out


def classify_licence(text: str) -> str:
    if not text:
        return "unknown"
    if NONCOMMERCIAL.search(text):
        return "noncommercial"
    if SAFE_CC.search(text):
        return "verified"
    return "unknown"


def parse_dataset_page(html: str, url: str) -> dict:
    tp = TextParser()
    tp.feed(html)
    full = " ".join(tp.text)
    lks = links(html, url)
    m = ITEM_RE.search(urllib.parse.urlparse(url).path)
    vid = m.group(2) if m else url.rsplit("/", 1)[-1]
    title = tp.h1 or re.sub(r"\s*-\s*VRP-REP.*$", "", tp.title) or vid
    variants = [slug for slug in kind_links(lks, "variants")]
    refs = []
    for u, t in lks:
        mm = ITEM_RE.search(urllib.parse.urlparse(u).path)
        if (mm and mm.group(1).lower() == "references") or "doi.org/" in u:
            refs.append({"text": t, "url": u, "doi": (DOI_RE.search(u).group(0) if DOI_RE.search(u) else None)})
    downloads = []
    for u, t in lks:
        if DOWNLOAD_RE.search(u) or re.search(r"download", t, re.I):
            if not ITEM_RE.search(urllib.parse.urlparse(u).path):
                downloads.append(u)
    lic = ""
    lm = re.search(r"(?i)(licen[cs]e[^.]{0,200}|creative commons[^.]{0,120}|CC[ -]BY[^.]{0,60}|CC0[^.]{0,40}|public domain[^.]{0,40})", full)
    if lm:
        lic = lm.group(0).strip()
    n = re.search(r"(\d+)\s+instances?", full, re.I)
    return {"vrprep_id": vid, "title": title, "variants": variants or [], "instances": int(n.group(1)) if n else None,
            "item_url": url, "download_urls": list(dict.fromkeys(downloads)), "licence_text": lic,
            "licence_class": classify_licence(lic), "references": refs, "status": "catalogued"}


# ---------------------------------------------------------------- discovery
def fetch(url):
    return acq.request(url, timeout=60, max_bytes=20 * 1024 * 1024).decode("utf-8", "replace")


def render(url):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("--render needs Playwright: pip install playwright && playwright install --with-deps chromium")
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.goto(url, wait_until="networkidle")
        html = page.content()
        b.close()
    return html


def discover_ids(base, args, log):
    """Return {vrprep_id: item_url} using the strategies in order."""
    found, variants, refs = {}, {}, {}
    for page_name in ("datasets.html", "variants.html", "references.html"):
        url = f"{base}/{page_name}"
        try:
            html = render(url) if args.render else fetch(url)
        except acq.AcquisitionError as e:
            log.append(f"- could not read {url}: {e}")
            continue
        lks = links(html, url)
        # follow simple pagination links once
        for u, t in lks:
            if re.search(r"[?&]page=\d+", u) and u.split("#")[0] not in (url,):
                try:
                    lks += links(render(u) if args.render else fetch(u), u)
                except acq.AcquisitionError:
                    pass
        for kind, target in (("datasets", found), ("variants", variants), ("references", refs)):
            for slug, (u, t) in kind_links(lks, kind).items():
                target.setdefault(slug, u)
        log.append(f"- {page_name}: {len(found)} dataset / {len(variants)} variant / {len(refs)} reference links so far")
    if not found and args.enumerate:
        y1, y2 = (int(x) for x in args.enumerate.split(":"))
        for year in range(y1, y2 + 1):
            miss = 0
            for n in range(1, 10000):
                vid = f"{year}-{n:04d}"
                url = f"{base}/datasets/item/{vid}.html"
                try:
                    fetch(url)
                    found[vid] = url
                    miss = 0
                except acq.AcquisitionError:
                    miss += 1
                    if miss >= args.max_miss:
                        break
                time.sleep(args.delay)
        log.append(f"- enumeration {args.enumerate}: {len(found)} dataset pages found")
    return found, variants, refs


def cmd_discover(args):
    base = args.base_url.rstrip("/")
    log = [f"# VRP-REP discovery report", "", f"Base URL: {base}", f"Started: {datetime.now(timezone.utc).isoformat()}", ""]
    found, variants, refs = discover_ids(base, args, log)
    if not found:
        log += ["", "**No dataset pages found.** The lists are probably built by JavaScript: re-run with `--render`, "
                    "or with `--enumerate 2014:2026`. The catalogue was left unchanged."]
        Path(args.report).write_text("\n".join(log) + "\n")
        print("\n".join(log))
        return 2
    datasets, failures = [], []
    for vid, url in sorted(found.items()):
        try:
            html = render(url) if args.render else fetch(url)
            datasets.append(parse_dataset_page(html, url))
        except acq.AcquisitionError as e:
            failures.append(f"{vid}: {e}")
        time.sleep(args.delay)
    cat = {"origin": "harvested", "base_url": base, "harvested_utc": datetime.now(timezone.utc).isoformat(),
           "method": "render" if args.render else ("enumerate" if args.enumerate and not variants else "static"),
           "datasets": datasets}
    # keep local status of previously downloaded datasets
    old = vr._load(ROOT / vr.CATALOGUE, {}).get("datasets", [])
    local = {d["vrprep_id"]: d for d in old if d.get("status") == "local"}
    for d in cat["datasets"]:
        if d["vrprep_id"] in local:
            d["status"], d["local_folder"] = "local", local[d["vrprep_id"]].get("local_folder")
    (ROOT / vr.CATALOGUE).write_text(json.dumps(cat, indent=1) + "\n")
    # variants glossary (adds codes seen on the site; keeps existing descriptions)
    gl = vr._load(ROOT / vr.VARIANTS, {"variants": {}})
    for slug, url in variants.items():
        gl["variants"].setdefault(vr.norm_variant(slug), {"description": None})["url"] = url
    for d in datasets:
        for s in d["variants"]:
            gl["variants"].setdefault(vr.norm_variant(s), {"description": None})
    (ROOT / vr.VARIANTS).write_text(json.dumps(gl, indent=2) + "\n")
    (ROOT / "data" / "vrprep" / "references.json").write_text(json.dumps(
        [{"id": k, "url": u} for k, u in sorted(refs.items())], indent=1) + "\n")
    by_lic = {}
    for d in datasets:
        by_lic[d["licence_class"]] = by_lic.get(d["licence_class"], 0) + 1
    log += ["", f"Datasets catalogued: **{len(datasets)}**", f"Variants seen: **{len(variants)}**",
            f"References seen: **{len(refs)}**", f"Licence classes: `{by_lic}`",
            f"Datasets without a download link: **{sum(not d['download_urls'] for d in datasets)}**"]
    if failures:
        log += ["", "Failures:"] + [f"- {f}" for f in failures]
    Path(args.report).write_text("\n".join(log) + "\n")
    print("\n".join(log))
    return 0


# ---------------------------------------------------------------- selection / download
def select(args):
    cat = vr.load_catalogue(ROOT)
    if cat.get("origin") != "harvested":
        raise SystemExit("catalogue is the offline seed (no download URLs); run `discover` first")
    want_v = {vr.norm_variant(v) for v in args.variant.split(",")} if args.variant else None
    want_d = set(args.dataset.split(",")) if args.dataset else None
    out = []
    for d in cat["datasets"]:
        if d.get("status") == "local" and not args.redownload:
            continue
        if want_d and d["vrprep_id"] not in want_d:
            continue
        variants = [vr.norm_variant(v) for v in d.get("variants", [])] or ["UNCLASSIFIED"]
        if want_v and not (want_v & set(variants)):
            continue
        if not d.get("download_urls"):
            continue
        out.append(d)
    return out[: args.max_datasets] if args.max_datasets else out


def gate(d, args):
    c = d.get("licence_class", "unknown")
    if c == "verified":
        return True, "licence verified (open)"
    if c == "noncommercial":
        return (True, "non-commercial licence accepted by flag") if args.allow_noncommercial else (False, "non-commercial licence: needs --allow-noncommercial")
    return False, "licence unclear: manual review"


def cmd_plan(args):
    for d in select(args):
        ok, why = gate(d, args)
        print(f"{d['vrprep_id']:10} {','.join(d['variants']) or 'UNCLASSIFIED':14} {d['title'][:48]:48} {'COMMIT' if ok else 'STAGE-ONLY':10} {why}")
    return 0


def cmd_download(args):
    stage_root = Path(args.staging)
    stage_root.mkdir(parents=True, exist_ok=True)
    cat = vr._load(ROOT / vr.CATALOGUE, {})
    selected = select(args)
    results = []
    for d in selected:
        vid = d["vrprep_id"]
        stage = stage_root / vid
        if stage.exists():
            shutil.rmtree(stage)
        (stage / "downloads").mkdir(parents=True)
        rec = {"vrprep_id": vid, "title": d["title"], "variants": d["variants"], "status": "failed", "files": 0, "xml_valid": 0, "xml_invalid": 0}
        try:
            archives = [acq.save_url(u, stage / "downloads" / acq.safe_name(urllib.parse.urlparse(u).path.split("/")[-1] or f"{vid}.zip")) for u in d["download_urls"]]
            acq.extract_archives(stage / "downloads")
            files = [p for p in (stage / "downloads").rglob("*") if p.is_file() and p.suffix.lower() in acq.DATA_EXTENSIONS]
            valid = []
            for p in files:
                if p.suffix.lower() == ".xml":
                    inst = vr.read_instance(p)
                    if inst.errors:
                        rec["xml_invalid"] += 1
                        rec.setdefault("xml_errors", []).append(f"{p.name}: {inst.errors[0]}")
                        continue
                    rec["xml_valid"] += 1
                valid.append(p)
            rec["files"] = len(valid)
            if not valid:
                raise acq.AcquisitionError("no valid data files in the archive(s)")
            ok, why = gate(d, args)
            rec["gate"] = why
            if not ok:
                rec["status"] = "staged_licence_review"
            else:
                variant = (d["variants"] or ["UNCLASSIFIED"])[0]
                folder = ROOT / vr.dataset_folder(vid, d["title"], variant)
                if folder.exists():
                    shutil.rmtree(folder)
                for p in valid:
                    rel = p.relative_to(stage / "downloads")
                    parts = [x for x in rel.parts[:-1] if not x.endswith("_contents")] + [rel.parts[-1]]  # drop extraction wrappers
                    dest = folder / Path(*[acq.safe_name(x) if i < len(parts) - 1 else x for i, x in enumerate(parts)])
                    if dest.exists():                      # same name from two archives: keep both, never overwrite
                        dest = dest.with_name(f"{dest.stem}__{len(list(dest.parent.glob(dest.stem + '*')))}{dest.suffix}")
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(p, dest)
                (folder / "SOURCE.json").write_text(json.dumps({
                    "vrprep_id": vid, "title": d["title"], "variants": d["variants"], "primary_variant": variant,
                    "item_url": d["item_url"], "download_urls": d["download_urls"],
                    "archives": [{"url": a["url"], "sha256": a["sha256"], "bytes": a["bytes"]} for a in archives],
                    "retrieved_utc": datetime.now(timezone.utc).isoformat(), "licence_text": d["licence_text"],
                    "licence_class": d["licence_class"], "licence_gate": why, "references": d["references"]}, indent=2) + "\n")
                rec["status"], rec["folder"] = "stored", folder.relative_to(ROOT).as_posix()
                for c in cat.get("datasets", []):
                    if c["vrprep_id"] == vid:
                        c["status"], c["local_folder"] = "local", rec["folder"]
        except (acq.AcquisitionError, OSError, Exception) as e:  # keep going: one bad dataset must not stop the batch
            rec["error"] = f"{type(e).__name__}: {e}"
        results.append(rec)
        time.sleep(args.delay)
    if cat:
        (ROOT / vr.CATALOGUE).write_text(json.dumps(cat, indent=1) + "\n")
    vr.write_inventory(ROOT)
    stored = [r for r in results if r["status"] == "stored"]
    lines = ["# VRP-REP download report", "", f"Selected: {len(selected)}  stored: {len(stored)}  "
             f"staged for licence review: {sum(r['status'] == 'staged_licence_review' for r in results)}  "
             f"failed: {sum(r['status'] == 'failed' for r in results)}", "",
             "| dataset | variants | status | files | xml valid/invalid | note |", "|---|---|---|---:|---|---|"]
    for r in results:
        lines.append(f"| {r['vrprep_id']} | {', '.join(r['variants'])} | {r['status']} | {r['files']} | "
                     f"{r['xml_valid']}/{r['xml_invalid']} | {r.get('gate') or r.get('error', '')} |")
    Path(args.report).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    (stage_root / "results.json").write_text(json.dumps(results, indent=1))
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"commit_allowed={'true' if stored else 'false'}\nstored={len(stored)}\n")
    return 0 if (stored or not selected) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["discover", "plan", "download"])
    ap.add_argument("--base-url", default=DEFAULT_BASE)
    ap.add_argument("--render", action="store_true", help="render pages with Playwright (JS-built lists)")
    ap.add_argument("--enumerate", help="YEAR1:YEAR2 id probing fallback")
    ap.add_argument("--max-miss", type=int, default=15)
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests (be polite)")
    ap.add_argument("--variant", help="comma-separated variant codes, e.g. VRPTW,CVRP")
    ap.add_argument("--dataset", help="comma-separated VRP-REP ids, e.g. 2014-0001")
    ap.add_argument("--max-datasets", type=int, default=0)
    ap.add_argument("--allow-noncommercial", action="store_true")
    ap.add_argument("--redownload", action="store_true")
    ap.add_argument("--staging", default="acquisition-staging/vrprep")
    ap.add_argument("--report", default="vrprep-report.md")
    args = ap.parse_args(argv)
    return {"discover": cmd_discover, "plan": cmd_plan, "download": cmd_download}[args.mode](args)


if __name__ == "__main__":
    sys.exit(main())
