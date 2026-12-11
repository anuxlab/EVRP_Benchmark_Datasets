#!/usr/bin/env python3
"""Harvest VRP-REP into variant-organised local storage.

Modes
  discover   crawl VRP-REP, write data/vrprep/{catalogue,references}.json + discovery report (no data files)
  plan       show what `download` would fetch for the given filters
  download   fetch dataset archives, extract safely, validate XML, skip files above the size limit and store the rest
             one folder per dataset: data/raw/VRPREP_<VARIANT>_<vrprep-id>_<slug>/<name>.<ext>
  organize   move files stored by earlier versions (flat in data/raw, or nested in data/raw/vrp-rep) into dataset folders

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
from evrp_bench import storage as st  # noqa: E402
from evrp_bench import vrprep as vr  # noqa: E402

DEFAULT_BASE = "https://www.vrp-rep.org"
ITEM_RE = re.compile(r"/(datasets|variants|references)/item/([^/?#]+?)(?:\.html)?(?:[?#].*)?$", re.I)
DOWNLOAD_RE = re.compile(r"/datasets/download/|\.(zip|tar|tgz|gz|xml|vrp|txt|dat)(\?|$)", re.I)
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"<>]+")
SAFE_CC = re.compile(r"\bCC0\b|public domain|\bCC[ -]BY(?![ -]N[CD])(?:[ -]SA)?\b|creative commons (?:attribution)(?![- ]non)", re.I)
CC_HREF = re.compile(r"creativecommons\.org/(licenses|publicdomain)/([a-z\-]+)/?([\d.]+)?", re.I)
NONCOMMERCIAL = re.compile(r"\bCC[ -]BY[ -]NC|non-?commercial", re.I)


YEAR_ID = re.compile(r"\b(20\d\d-\d{4})\b")          # VRP-REP dataset ids look like 2016-0020
BROWSER_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36 evrp-benchmark-datasets"


def get(url, ua=None):
    """GET that never raises: returns (status, text). status 0 = network error (text holds the reason)."""
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": ua or BROWSER_UA, "Accept": "text/html,application/json,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read(20 * 1024 * 1024).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read(4000).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"


class Debug:
    """Collects everything needed to understand a failed discovery from the workflow artifact alone."""
    def __init__(self, directory):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.probes, self.responses = [], []

    def probe(self, label, url, status, text):
        title = re.search(r"<title[^>]*>(.*?)</title>", text or "", re.I | re.S)
        self.probes.append({"label": label, "url": url, "status": status, "bytes": len(text or ""),
                            "title": " ".join(title.group(1).split()) if title else None,
                            "anchors": len(re.findall(r"<a\s", text or "", re.I)),
                            "blocked_hint": bool(re.search(r"just a moment|cloudflare|captcha|access denied", text or "", re.I))})

    def save(self, name, content):
        mode = "wb" if isinstance(content, bytes) else "w"
        with open(self.dir / name, mode, **({} if mode == "wb" else {"encoding": "utf-8"})) as f:
            f.write(content[:400_000])

    def finish(self):
        (self.dir / "probes.json").write_text(json.dumps(self.probes, indent=1))
        (self.dir / "responses.json").write_text(json.dumps(self.responses, indent=1))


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


def licence_from_links(lks) -> str:
    """Licence badges are usually links to creativecommons.org/... rather than text."""
    for u, _t in lks:
        m = CC_HREF.search(u)
        if m:
            kind, code, ver = m.groups()
            if kind.lower() == "publicdomain":
                return "CC0 1.0 (public domain dedication)" if code.lower() == "zero" else "public domain"
            return f"CC {code.upper()} {ver or ''}".strip()
    return ""


def rank_downloads(urls, vid):
    """Prefer links that name the dataset id or the /datasets/download/ endpoint over generic menu links."""
    pref = [u for u in urls if vid in u or "/datasets/download/" in u]
    return pref or list(urls)


def parse_dataset_page(html: str, url: str) -> dict:
    tp = TextParser()
    tp.feed(html)
    full = " ".join(tp.text)
    lks = links(html, url)
    m = ITEM_RE.search(urllib.parse.urlparse(url).path)
    vid = m.group(2) if m else url.rsplit("/", 1)[-1]
    heading = tp.h1 or re.sub(r"\s*-\s*VRP-REP.*$", "", tp.title) or vid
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
    lic = licence_from_links(lks)
    lm = None if lic else re.search(r"(?i)(licen[cs]e[^.]{0,200}|creative commons[^.]{0,120}|CC[ -]BY[^.]{0,60}|CC0[^.]{0,40}|public domain[^.]{0,40})", full)
    if lm:
        lic = lm.group(0).strip()
    vis = re.search(r"Visibility\W{0,6}(Public|Private)", full, re.I)
    owner = None
    for u, t in lks:                                       # the owner is linked to a user/profile page (best effort)
        if re.search(r"/(profile|users?|contributors?)/[^/?#]+", urllib.parse.urlparse(u).path) and t.strip() and len(t) < 80:
            owner = {"name": " ".join(t.split()), "url": u}
            break
    n = re.search(r"(\d+)\s+instances?", full, re.I)
    ranked = rank_downloads(list(dict.fromkeys(downloads)), vid)
    title = vr.better_title(heading, ranked, refs, tp.title, vid)       # the page heading is the placeholder "Dataset"
    return {"vrprep_id": vid, "title": title, "variants": variants or [], "instances": int(n.group(1)) if n else None,
            "item_url": url, "download_urls": ranked, "licence_text": lic,
            "licence_class": classify_licence(lic), "references": refs, "status": "catalogued",
            "visibility": vis.group(1).lower() if vis else "unknown", "owner": owner, "alias": heading}


def merge_records(static, rendered):
    """Prefer the rendered page where it knows more (licence, variants, references, download links)."""
    out = dict(static)
    if rendered["licence_class"] != "unknown" or (rendered["licence_text"] and not static["licence_text"]):
        out["licence_text"], out["licence_class"] = rendered["licence_text"], rendered["licence_class"]
    for k in ("variants", "download_urls", "references"):
        seen = {json.dumps(x, sort_keys=True) for x in static[k]}
        out[k] = list(static[k]) + [x for x in rendered[k] if json.dumps(x, sort_keys=True) not in seen]
    if rendered.get("visibility", "unknown") != "unknown":
        out["visibility"] = rendered["visibility"]
    if rendered.get("owner") and not static.get("owner"):
        out["owner"] = rendered["owner"]
    if rendered.get("instances") and not static.get("instances"):
        out["instances"] = rendered["instances"]
    out["download_urls"] = rank_downloads(out["download_urls"], static["vrprep_id"])
    return out


# ---------------------------------------------------------------- discovery
def fetch(url):
    return acq.request(url, timeout=60, max_bytes=20 * 1024 * 1024).decode("utf-8", "replace")


def render(url, dbg=None, tag="page"):
    """Render with Playwright; also records every network response (the JSON/XHR behind JS-built lists)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("--render needs Playwright: pip install playwright && playwright install --with-deps chromium")
    bodies = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(user_agent=BROWSER_UA)

        def on_response(r):
            try:
                ctype = r.headers.get("content-type", "")
                rec = {"page": tag, "url": r.url, "status": r.status, "content_type": ctype}
                if any(k in ctype for k in ("json", "xml", "text", "javascript")) and "google" not in r.url:
                    body = r.text()
                    rec["bytes"] = len(body)
                    rec["sample"] = body[:600]
                    bodies.append(body)
                if dbg is not None:
                    dbg.responses.append(rec)
            except Exception:  # noqa: BLE001  (redirects / aborted requests have no body)
                pass
        page.on("response", on_response)
        page.goto(url, wait_until="networkidle")
        page.wait_for_timeout(2500)
        for sel in ("select[name$='_length']", "select.dataTables_length", "select[name='length']"):
            try:                                           # DataTables-style "show N entries": pick the largest
                opts = page.eval_on_selector(sel, "e => Array.from(e.options).map(o => o.value)")
                if opts:
                    page.select_option(sel, opts[-1])
                    page.wait_for_timeout(1500)
                    break
            except Exception:  # noqa: BLE001
                continue
        for _ in range(4):                                 # trigger lazy / infinite-scroll lists
            page.mouse.wheel(0, 4000)
            page.wait_for_timeout(500)
        html = page.content()
        if dbg is not None:
            try:
                dbg.save(f"{tag}-rendered.png", page.screenshot(full_page=True))
            except Exception:  # noqa: BLE001
                pass
        b.close()
    return html + "\n<!--network-bodies-->\n" + "\n".join(bodies)


def known_ids():
    """Dataset ids this repository already references (acquisition/sources.json) - used as sanity probes."""
    try:
        src = json.loads((ROOT / "acquisition" / "sources.json").read_text())["sources"]
    except Exception:  # noqa: BLE001
        return []
    return sorted({v["source_id"] for v in src.values() if v.get("adapter") == "vrp_rep" and v.get("source_id")})


def discover_ids(base, args, log, dbg):
    """Return ({vrprep_id: item_url}, {variant slug: url}, {reference id: url}). Strategies, in order:
    anchors in static HTML -> anchors/ids in rendered DOM + network bodies -> ids in text -> id enumeration."""
    found, variants, refs = {}, {}, {}

    def absorb(page_name, html):
        lks = links(html, f"{base}/{page_name}")
        for kind, target in (("datasets", found), ("variants", variants), ("references", refs)):
            for slug, (u, _t) in kind_links(lks, kind).items():
                target.setdefault(slug, u)
        if page_name == "datasets.html":                    # ids present as plain text / JSON (no anchors)
            for vid in YEAR_ID.findall(html):
                found.setdefault(vid, f"{base}/datasets/item/{vid}.html")
        return lks

    for page_name in ("datasets.html", "variants.html", "references.html"):
        url = f"{base}/{page_name}"
        status, html = get(url)
        dbg.probe(f"static {page_name}", url, status, html)
        dbg.save(f"{page_name}-static.html", html)
        absorb(page_name, html)
        if args.render:
            try:
                rendered = render(url, dbg, page_name.replace(".html", ""))
                dbg.probe(f"rendered {page_name}", url, 200, rendered)
                dbg.save(f"{page_name}-rendered.html", rendered)
                lks = absorb(page_name, rendered)
                for u, _t in lks:                           # follow pagination once
                    if re.search(r"[?&]page=\d+", u) and u.split("#")[0] != url:
                        absorb(page_name, render(u, dbg, "page"))
            except SystemExit:
                raise
            except Exception as e:  # noqa: BLE001
                log.append(f"- render failed for {page_name}: {type(e).__name__}: {e}")
        log.append(f"- {page_name}: HTTP {status}; running totals {len(found)} dataset / {len(variants)} variant / {len(refs)} reference")

    for vid in known_ids():                                  # does a known item page exist and is it reachable?
        url = f"{base}/datasets/item/{vid}.html"
        st, html = get(url)
        dbg.probe(f"known item {vid}", url, st, html)
        dbg.save(f"item-{vid}.html", html)
        n_anchors = len(re.findall(r"<a\s", html, re.I))
        log.append(f"- known item {vid}: HTTP {st}, {n_anchors} anchors")
        if st == 200:
            found.setdefault(vid, url)

    if len(found) <= len(known_ids()) and not args.no_enumerate:
        y1, y2 = (int(x) for x in (args.enumerate or f"2014:{datetime.now(timezone.utc).year}").split(":"))
        codes = {}
        for year in range(y1, y2 + 1):
            miss = 0
            for n in range(1, 10000):
                vid = f"{year}-{n:04d}"
                url = f"{base}/datasets/item/{vid}.html"
                st, html = get(url)
                codes[st] = codes.get(st, 0) + 1
                if st == 200:
                    found[vid] = url
                    miss = 0
                else:
                    miss += 1
                    if miss >= args.max_miss:
                        break
                time.sleep(args.delay)
        log.append(f"- id enumeration {y1}:{y2}: {len(found)} dataset pages; HTTP status counts {codes}")
    return found, variants, refs


def cmd_discover(args):
    base = args.base_url.rstrip("/")
    log = [f"# VRP-REP discovery report", "", f"Base URL: {base}", f"Started: {datetime.now(timezone.utc).isoformat()}", ""]
    dbg = Debug(args.debug_dir)
    found, variants, refs = discover_ids(base, args, log, dbg)
    if not found:
        dbg.finish()
        log += ["", "**No dataset pages found.** The catalogue was left unchanged. Open the `vrprep-debug/` artifact: "
                    "`probes.json` shows the HTTP status, title and anchor count of every page requested (look for 403/blocked hints), "
                    "`*-rendered.html` / `*.png` show what the browser saw, and `responses.json` lists the network calls behind the lists."]
        Path(args.report).write_text("\n".join(log) + "\n")
        print("\n".join(log))
        return 2
    datasets, failures = [], []
    for vid, url in sorted(found.items()):
        try:
            st, html = get(url)
            rendered = False
            if st != 200 and args.render:
                html, st, rendered = render(url, dbg, "item"), 200, True
            if st != 200:
                raise acq.AcquisitionError(f"HTTP {st}")
            rec = parse_dataset_page(html, url)
            if rendered and not rec["variants"] and not rec["download_urls"]:
                raise acq.AcquisitionError("not a dataset page (no variants and no download link)")   # e.g. '2012-2013' in text
            if args.render and not rendered and (not rec["download_urls"] or not rec["variants"] or rec["licence_class"] == "unknown"):
                rec = merge_records(rec, parse_dataset_page(render(url, dbg, "item"), url))   # details built by JavaScript
            datasets.append(rec)
            if len(datasets) <= 3:
                dbg.save(f"item-{vid}-parsed.json", json.dumps(rec, indent=1))
        except acq.AcquisitionError as e:
            failures.append(f"{vid}: {e}")
        time.sleep(args.delay)
    dbg.finish()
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
class DownloadFailure(Exception):
    def __init__(self, message, attempts=None):
        super().__init__(message)
        self.attempts = attempts or []


def select(args):
    """Datasets still to fetch: public (never private), not already in data/raw, matching the filters."""
    cat = vr.load_catalogue(ROOT)
    if cat.get("origin") != "harvested":
        raise SystemExit("catalogue is the offline seed (no download URLs); run `discover` first")
    have = vr.local_ids(ROOT)
    want_v = {vr.norm_variant(v) for v in args.variant.split(",")} if args.variant else None
    want_d = set(args.dataset.split(",")) if args.dataset else None
    out = []
    for d in cat["datasets"]:
        if d.get("visibility") == "private":              # VRP-REP: private datasets are for their owner's private link only
            continue
        if d["vrprep_id"] in have and not args.redownload:
            continue
        if want_d and d["vrprep_id"] not in want_d:
            continue
        variants = [vr.norm_variant(v) for v in d.get("variants", [])] or ["UNCLASSIFIED"]
        if want_v and not (want_v & set(variants)):
            continue
        if not d.get("download_urls") and not args.render:
            continue
        out.append(d)
    return out[: args.max_datasets] if args.max_datasets else out


def cmd_plan(args):
    for d in select(args):
        print(f"{d['vrprep_id']:10} {','.join(d['variants']) or 'UNCLASSIFIED':14} {d['title'][:60]}")
    return 0


def _attempt_record(url, status=None, headers=None, snippet="", via="http", error=None):
    keep = {k: v for k, v in (headers or {}).items() if k.lower() in ("www-authenticate", "location", "content-type", "content-length", "set-cookie")}
    return {"via": via, "url": url, "status": status, "headers": keep, "snippet": (snippet or "")[:200], "error": error}


def http_fetch(url, target: Path, referer, opener):
    """Download one file with browser-like headers and the session cookies of the item page."""
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA, "Referer": referer, "Accept": "*/*"})
    try:
        resp = opener.open(req, timeout=120)
    except urllib.error.HTTPError as e:
        raise DownloadFailure(f"HTTP {e.code}", [_attempt_record(url, e.code, dict(e.headers), e.read(300).decode("utf-8", "replace"))])
    except Exception as e:  # noqa: BLE001
        raise DownloadFailure(str(e), [_attempt_record(url, error=f"{type(e).__name__}: {e}")])
    ctype = resp.headers.get("Content-Type", "")
    if "text/html" in ctype:                            # a login / error page, not a data file
        raise DownloadFailure("HTML page instead of a data file", [_attempt_record(url, resp.status, dict(resp.headers), resp.read(300).decode("utf-8", "replace"))])
    import hashlib
    target.parent.mkdir(parents=True, exist_ok=True)
    digest, total = hashlib.sha256(), 0
    with target.open("wb") as dst:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            total += len(chunk)
            if total > acq.MAX_DOWNLOAD_BYTES:
                target.unlink(missing_ok=True)
                raise DownloadFailure("download exceeds the configured size limit", [_attempt_record(url, error="size limit")])
            digest.update(chunk)
            dst.write(chunk)
    if total == 0:
        target.unlink(missing_ok=True)
        raise DownloadFailure("empty response", [_attempt_record(url, resp.status, error="0 bytes")])
    return {"url": url, "sha256": digest.hexdigest(), "bytes": total, "via": "http", "path": target}


class BrowserSession:
    """One Chromium instance reused for all datasets; clicks the page's own Download control so that any
    session, token or JavaScript the site needs is supplied by the browser itself."""
    def __init__(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise SystemExit("--render needs Playwright: pip install playwright && playwright install --with-deps chromium")
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch()
        self._ctx = self._browser.new_context(user_agent=BROWSER_UA, accept_downloads=True)

    def download(self, item_url, dest_dir: Path, vid):
        import hashlib
        page = self._ctx.new_page()
        seen = []
        page.on("response", lambda r: seen.append((r.status, r.url)) if r.status >= 400 else None)
        try:
            page.goto(item_url, wait_until="networkidle")
            page.wait_for_timeout(1500)
            cand = page.locator("a[href*='download' i], a:has-text('Download'), button:has-text('Download'), [role=button]:has-text('Download')")
            n = min(cand.count(), 10)
            for i in range(n):
                try:
                    with page.expect_download(timeout=int(os.environ.get("VRPREP_CLICK_TIMEOUT_MS", "20000"))) as info:
                        cand.nth(i).click()
                    dl = info.value
                    name = acq.safe_name(dl.suggested_filename or f"{vid}.zip")
                    dest_dir.mkdir(parents=True, exist_ok=True)
                    target = dest_dir / name
                    dl.save_as(str(target))
                    data = target.read_bytes()
                    if not data:
                        raise DownloadFailure("browser download was empty")
                    return {"url": f"{item_url}#browser-download", "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                            "via": "browser", "path": target, "page_html": page.content()}
                except DownloadFailure:
                    raise
                except Exception:  # noqa: BLE001  (this control did not start a download; try the next one)
                    if page.url.split("#")[0] != item_url:          # the click navigated away (e.g. to an error page)
                        page.goto(item_url, wait_until="networkidle")
                        page.wait_for_timeout(500)
                    continue
            raise DownloadFailure("browser: no download was triggered", [_attempt_record(page.url, via="browser", error=f"{n} Download controls tried; failed responses: {seen[:5]}")])
        finally:
            page.close()

    def close(self):
        try:
            self._browser.close()
        finally:
            self._pw.stop()


def fetch_archives(d, stage, args, holder):
    """HTTP first (ranked candidates, session cookies, Referer), then the browser. Every attempt is recorded."""
    import urllib.request
    from http.cookiejar import CookieJar
    dl_dir = stage / "downloads"
    attempts = []
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    try:                                                  # prime the session like a browser visit would
        opener.open(urllib.request.Request(d["item_url"], headers={"User-Agent": BROWSER_UA}), timeout=60).read(1000)
    except Exception:  # noqa: BLE001
        pass
    for u in d.get("download_urls", [])[:3]:
        name = acq.safe_name(urllib.parse.urlparse(u).path.rsplit("/", 1)[-1] or f"{d['vrprep_id']}.zip")
        if "." not in name:
            name += ".zip"
        try:
            return [http_fetch(u, dl_dir / name, d["item_url"], opener)], attempts
        except DownloadFailure as e:
            attempts += e.attempts
    if args.render:
        if holder.get("browser") is None:
            holder["browser"] = BrowserSession()
        try:
            return [holder["browser"].download(d["item_url"], dl_dir, d["vrprep_id"])], attempts
        except DownloadFailure as e:
            attempts += e.attempts
    raise DownloadFailure("all download attempts failed", attempts)


def process_dataset(d, args, fetch, stage_root):
    """Fetch, extract safely, validate XML, skip files above the size limit, store flat in data/raw."""
    vid = d["vrprep_id"]
    stage = stage_root / vid
    if stage.exists():
        shutil.rmtree(stage)
    (stage / "downloads").mkdir(parents=True)
    rec = {"vrprep_id": vid, "title": d["title"], "variants": d["variants"], "status": "failed", "files": 0,
           "skipped_large": [], "compressed": [], "invalid_xml": [], "attempts": []}
    try:
        archives, rec["attempts"] = fetch(d, stage)
        for a in archives:                                   # the browser saw the rendered page: learn variants it showed
            if a.get("page_html"):
                merged = merge_records(d, parse_dataset_page(a["page_html"], d["item_url"]))
                d = {**d, "variants": merged["variants"]}
                rec["variants"] = d["variants"]
        acq.extract_archives(stage / "downloads")
        files = [p for p in (stage / "downloads").rglob("*") if p.is_file() and p.suffix.lower() in acq.DATA_EXTENSIONS]
        keep = []
        for p in sorted(files):
            rel = p.relative_to(stage / "downloads").as_posix()
            if p.suffix.lower() == ".xml":                     # very large XML is checked as a stream, not loaded as a tree
                bad = st.xml_problem(p) if p.stat().st_size > 50 * 1048576 else (vr.read_instance(p).errors or None)
                if bad:
                    rec["invalid_xml"].append(rel)
                    continue
            keep.append(p)
        if not keep:
            raise acq.AcquisitionError("no usable data files (everything was too large or invalid)")
        variant = vr.norm_variant((d["variants"] or ["UNCLASSIFIED"])[0])
        folder = ROOT / vr.RAW / vr.folder_name(variant, vid, d["title"])
        if folder.exists() and args.redownload:
            shutil.rmtree(folder)
        for p in keep:
            rel = p.relative_to(stage / "downloads")
            parts = [x for x in rel.parts if not x.endswith("_contents")]
            stem = "-".join(acq.safe_name(Path(x).stem if i == len(parts) - 1 else x) for i, x in enumerate(parts))
            dest, n = folder / f"{stem}{p.suffix}", 2
            while dest.exists():                              # same name from two archives: keep both
                dest = folder / f"{stem}__{n}{p.suffix}"
                n += 1
            written = st.store_file(p, dest, int(args.max_file_mb * 1048576), int(args.part_mb * 1048576))   # large files: gzip / split, never skipped
            if written[0] != dest:
                rec["compressed"].append({"file": rel.as_posix(), "mb": round(p.stat().st_size / 1048576, 1),
                                          "stored_as": [w.name for w in written]})
        rec["folder"] = folder.relative_to(ROOT).as_posix()
        rec["status"], rec["files"], rec["variant"] = "stored", len(keep), variant
    except DownloadFailure as e:
        rec["error"], rec["attempts"] = f"DownloadFailure: {e}", e.attempts
    except (acq.AcquisitionError, OSError) as e:
        rec["error"] = f"{type(e).__name__}: {e}"
    return rec


def finish_batch(args, results, selected, stage_root, catalogue_updated):
    stored = [r for r in results if r["status"] == "stored"]
    failed = [r for r in results if r["status"] == "failed"]
    skipped_large = sum(len(r["skipped_large"]) for r in results)
    compressed = sum(len(r.get("compressed", [])) for r in results)
    lines = ["# VRP-REP download report", "",
             f"Selected: {len(selected)}  stored: {len(stored)} datasets / {sum(r['files'] for r in stored)} files  "
             f"failed: {len(failed)}  not attempted after repeated failures: {sum(r['status'] == 'skipped' for r in results)}  "
             f"large files stored compressed: {compressed}  files skipped: {skipped_large}", ""]
    if results and not stored and failed:
        lines += ["**Nothing was stored.** `acquisition-staging/vrprep/results.json` lists every download attempt (URL, HTTP status, "
                  "WWW-Authenticate / Location / Content-Type, body snippet). HTTP 401 means the site wants credentials; do not "
                  "work around a login - download in a browser and copy the files into `data/raw/` yourself.", ""]
    if stored:
        lines += ["## Rows for `data/raw/README.md` (renumber as you like)", "", "| # | Dataset | Variant | Source |", "|---|---|---|---|"]
        for i, r in enumerate(stored, 1):
            src = next((d["item_url"] for d in selected if d["vrprep_id"] == r["vrprep_id"]), "")
            lines.append(f"| {i} | {r['title']} ({r['vrprep_id']}) | {r.get('variant', '')} | {src} |")
        lines.append("")
    if compressed:
        lines += ["## Large files stored compressed (complete, lossless)", "", "| dataset | file | MB | stored as |", "|---|---|---:|---|"]
        lines += [f"| {r['vrprep_id']} | {x['file']} | {x['mb']} | {', '.join(x['stored_as'])} |" for r in results for x in r.get("compressed", [])]
        lines.append("")
    if skipped_large:
        lines += ["## Large files skipped", "", "| dataset | file | MB |", "|---|---|---:|"]
        lines += [f"| {r['vrprep_id']} | {x['file']} | {x['mb']} |" for r in results for x in r["skipped_large"]]
        lines.append("")
    if failed:
        lines += ["## Failed", ""] + [f"- {r['vrprep_id']}: {r.get('error', '')}" for r in failed] + [""]
    text = "\n".join(lines) + "\n"
    Path(args.report).write_text(text)
    print(text)
    (stage_root / "results.json").write_text(json.dumps(results, indent=1, default=str))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(text)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"stored={len(stored)}\n")
    return 0 if (stored or not selected or catalogue_updated or not failed) else 1


def cmd_download(args):
    catalogue_updated = False
    if vr.load_catalogue(ROOT).get("origin") != "harvested":      # first run: discover automatically
        print("Catalogue is the offline seed (no download URLs) -> running discovery first.\n")
        d_args = argparse.Namespace(**{**vars(args), "report": str(Path(args.report).with_suffix(".discover.md"))})
        rc = cmd_discover(d_args)
        if rc != 0:
            return rc
        catalogue_updated = True
    stage_root = Path(args.staging)
    stage_root.mkdir(parents=True, exist_ok=True)
    selected = select(args)
    holder, results, streak = {"browser": None}, [], 0
    fetch = lambda d, stage: fetch_archives(d, stage, args, holder)  # noqa: E731
    try:
        for i, d in enumerate(selected):
            if streak >= args.abort_after:                           # do not hammer a site that keeps refusing
                results += [{"vrprep_id": x["vrprep_id"], "title": x["title"], "variants": x["variants"], "status": "skipped",
                             "files": 0, "skipped_large": [], "compressed": [], "invalid_xml": [], "attempts": [],
                             "error": f"not attempted after {streak} consecutive failures"} for x in selected[i:]]
                break
            rec = process_dataset(d, args, fetch, stage_root)
            results.append(rec)
            streak = streak + 1 if rec["status"] == "failed" else 0
            time.sleep(args.delay)
    finally:
        if holder["browser"] is not None:
            holder["browser"].close()
    return finish_batch(args, results, selected, stage_root, catalogue_updated)


def retitle_catalogue(root=None) -> dict:
    """Give every catalogue entry a readable title (VRP-REP pages only say "Dataset"). Returns {vrprep_id: title}."""
    path = (root or ROOT) / vr.CATALOGUE
    cat = vr._load(path, {})
    out = {}
    for d in cat.get("datasets", []):
        if vr.is_generic_title(d.get("title")):
            d["title"] = vr.better_title(d.get("title"), d.get("download_urls"), d.get("references"), None, d["vrprep_id"])
        out[d["vrprep_id"]] = d["title"]
    if cat.get("datasets"):
        path.write_text(json.dumps(cat, indent=1) + "\n")
    return out


def retitle_folders(raw: Path) -> int:
    """Rename VRPREP_<V>_<id>_dataset (or a folder without slug) to VRPREP_<V>_<id>_<readable-slug>. Files are only moved."""
    titles = retitle_catalogue()
    renamed = 0
    for p in sorted(raw.glob("VRPREP_*")) if raw.exists() else []:
        info = vr.parse_folder_name(p.name) if p.is_dir() else None
        if not info or (info.get("slug") or "dataset") != "dataset" or info["id"] not in titles:
            continue
        new = raw / vr.folder_name(info["variant"], info["id"], titles[info["id"]])
        if new != p and not new.exists() and vr.slugify(titles[info["id"]]) not in ("", "dataset"):
            shutil.move(str(p), str(new))
            renamed += 1
    return renamed


def cmd_organize(args):
    """Move VRP-REP files into one folder per dataset: ``data/raw/VRPREP_<VARIANT>_<id>_<slug>/``.

    Handles files stored directly in data/raw/ (VRPREP_<VARIANT>_<id>_<name>.<ext>) and the older nested layout
    (data/raw/vrp-rep/<VARIANT>/<id>_<slug>/...), and removes the extra metadata files those layouts produced. Files are only
    moved, never re-downloaded, so git records renames and the repository does not grow. Safe to run again."""
    raw = ROOT / vr.RAW
    retitle_catalogue()                                                                          # readable titles first, so moved files get readable folders
    titles = {d["vrprep_id"]: d["title"] for d in vr._load(ROOT / vr.CATALOGUE, {}).get("datasets", [])}
    moved = removed = 0

    def put(src: Path, variant, vid, name, ext, slug_hint=""):
        nonlocal moved
        folder = raw / vr.folder_name(variant, vid, titles.get(vid) or slug_hint)
        dest, n = folder / f"{name}.{ext}", 2
        while dest.exists():
            dest = folder / f"{name}__{n}.{ext}"
            n += 1
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest))
        moved += 1

    for f in sorted(p for p in raw.iterdir() if p.is_file()) if raw.exists() else []:          # files directly in data/raw
        info = vr.parse_flat_name(f.name)
        if info:
            put(f, info["variant"], info["id"], info["name"], info["ext"])
    nested = raw / "vrp-rep"
    if nested.exists():                                                                          # data/raw/vrp-rep/<V>/<id>_<slug>/
        for ds in sorted(p for v in nested.iterdir() if v.is_dir() for p in v.iterdir() if p.is_dir()):
            vid, _, slug = ds.name.partition("_")
            for f in sorted(p for p in ds.rglob("*") if p.is_file()):
                if f.name in ("SOURCE.json", "README.md", "NOTICE.md"):
                    f.unlink()
                    removed += 1
                    continue
                parts = list(f.relative_to(ds).parts)
                stem = "-".join(acq.safe_name(Path(x).stem if i == len(parts) - 1 else x) for i, x in enumerate(parts))
                put(f, ds.parent.name, vid, stem, f.suffix.lstrip("."), slug)
        for d in sorted(nested.rglob("*"), key=lambda q: len(q.parts), reverse=True):
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
        for f in (nested / "README.md", nested / "NOTICE.md"):
            if f.exists():
                f.unlink()
        if nested.exists() and not any(nested.iterdir()):
            nested.rmdir()
    for name in ("inventory.csv", "references.json", "LICENCE_REVIEW.csv", "CITATIONS.md"):   # extra files of earlier layouts
        f = ROOT / "data" / "vrprep" / name
        if f.exists():
            f.unlink()
            removed += 1
    manual = ROOT / "data" / "vrprep" / "manual"
    if manual.exists() and not any(p for p in manual.iterdir() if p.name != "README.md"):
        shutil.rmtree(manual)
    renamed = retitle_folders(raw)
    folders = len(vr.local_folders(ROOT))
    print(f"organize: renamed {renamed} dataset folder(s) to readable names")
    print(f"organize: moved {moved} file(s) into dataset folders ({folders} dataset folders in data/raw), removed {removed} metadata file(s)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["discover", "plan", "download", "organize"])
    ap.add_argument("--base-url", default=DEFAULT_BASE)
    ap.add_argument("--render", action="store_true", help="use Playwright (JavaScript-built lists, browser downloads)")
    ap.add_argument("--enumerate", help="YEAR1:YEAR2 id probing (default 2014:<current year>, automatic when nothing else is found)")
    ap.add_argument("--no-enumerate", action="store_true", help="disable the automatic id-enumeration fallback")
    ap.add_argument("--debug-dir", default="vrprep-debug", help="where discovery diagnostics are written")
    ap.add_argument("--max-miss", type=int, default=15)
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests (be polite)")
    ap.add_argument("--variant", help="comma-separated variant codes, e.g. VRPTW,CVRP")
    ap.add_argument("--dataset", help="comma-separated VRP-REP ids, e.g. 2014-0001")
    ap.add_argument("--max-datasets", type=int, default=0)
    ap.add_argument("--max-file-mb", type=float, default=50.0, help="store files larger than this gzip-compressed (nothing is skipped)")
    ap.add_argument("--part-mb", type=float, default=90.0, help="split a compressed file larger than this into parts (GitHub rejects files above 100 MB)")
    ap.add_argument("--redownload", action="store_true")
    ap.add_argument("--abort-after", type=int, default=5, help="stop after this many consecutive failed datasets")
    ap.add_argument("--staging", default="acquisition-staging/vrprep")
    ap.add_argument("--report", default="vrprep-report.md")
    args = ap.parse_args(argv)
    return {"discover": cmd_discover, "plan": cmd_plan, "download": cmd_download, "organize": cmd_organize}[args.mode](args)


if __name__ == "__main__":
    sys.exit(main())
