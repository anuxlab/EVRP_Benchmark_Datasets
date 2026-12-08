"""The main dataset index: one row per dataset and problem variant.

Files written (by ``evrp index --write``):

* ``data/dataset_index.csv``  - the human-friendly table. Columns, exactly:
  ``sl_no, variant_name, dataset_name, local_source, dataset_source, author_name, cited_source_link``
* ``data/dataset_index.json`` - the same rows plus machine fields (``dataset_id``, ``file_count``, ``files``).

Unknown values are written as ``NA``. Cells you edit by hand are never overwritten: the generator only fills cells that are
``NA`` (set a cell back to ``NA`` to let it be filled again). ``local_source`` always reflects what is really in the repository.
Rows you add by hand are kept. The count badges between the ``INDEX-BADGES`` markers of README.md are refreshed at the same time.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from .paths import repo_root
from . import vrprep as vr

COLUMNS = ["sl_no", "variant_name", "dataset_name", "local_source", "dataset_source", "author_name", "cited_source_link"]
NA = "NA"
REPO_URL = "https://github.com/anuxlab/EVRP_Benchmark_Datasets"
BRANCH = "main"
CSV_PATH = Path("data") / "dataset_index.csv"
JSON_PATH = Path("data") / "dataset_index.json"
DATA_EXT = {".evrp", ".txt", ".xml", ".csv", ".vrp", ".dat", ".tsp", ".sol", ".zip", ".json"}
SKIP_NAMES = {"dataset.json", "README.md", "checksums.sha256", ".gitkeep"}
STATS_START, STATS_END = "<!-- INDEX-BADGES:START -->", "<!-- INDEX-BADGES:END -->"


def _blob(path: str, repo_url=REPO_URL, branch=BRANCH) -> str:
    return f"{repo_url}/blob/{branch}/{path}"


def _tree(path: str, repo_url=REPO_URL, branch=BRANCH) -> str:
    return f"{repo_url}/tree/{branch}/{path}"


def _na(v) -> str:
    v = (v or "").strip() if isinstance(v, str) else v
    return v if v else NA


def _data_files(folder: Path, root: Path) -> list:
    """Data files below an EVRP dataset folder (README / checksum / metadata files do not count)."""
    if not folder.is_dir():
        return []
    out = []
    for p in sorted(folder.rglob("*")):
        if (p.is_file() and p.name not in SKIP_NAMES and not p.name.lower().startswith("readme")
                and p.suffix.lower() in DATA_EXT and not p.name.startswith(".")):
            out.append(p.relative_to(root).as_posix())
    return out


def _common_folder(paths: list) -> str:
    parts = [p.split("/")[:-1] for p in paths]
    common = []
    for segs in zip(*parts):
        if len(set(segs)) != 1:
            break
        common.append(segs[0])
    return "/".join(common)


def _format_citation(c: dict) -> str:
    bits = [c.get("authors") or "", f"({c['year']})" if c.get("year") else "", c.get("title") or "", c.get("venue") or ""]
    return ". ".join(b.strip(" .") for b in bits if b).strip() or NA


def _evrp_rows(root: Path, repo_url, branch) -> list:
    reg = json.loads((root / "data/registry/evrp_dataset_registry.json").read_text())
    cites = reg.get("citation_sources", {})
    rows = []
    for d in reg["datasets"]:
        folder = d.get("repository_folder") or ""
        files = _data_files(root / folder, root) if folder else []
        local = _tree(_common_folder(files), repo_url, branch) if files else NA
        cs = [cites[c] for c in d.get("related_citation_ids", []) if c in cites]
        rows.append({
            "variant_name": (d.get("problem_families") or [NA])[0],
            "dataset_name": d["name"],
            "local_source": local,
            "dataset_source": " | ".join(_format_citation(c) for c in cs) or NA,
            "author_name": " | ".join((c.get("authors") or NA) for c in cs) or NA,
            "cited_source_link": " | ".join((c.get("url") or (f"https://doi.org/{c['doi']}" if c.get("doi") else NA)) for c in cs) or NA,
            "dataset_id": d["dataset_id"], "files": files})
    return rows


AUTHOR_RE = re.compile(r"^(?P<a>[^()]{3,150}?)[\s,]*\(?(?:19|20)\d\d")


def _authors_from_reference(text: str) -> str:
    m = AUTHOR_RE.match((text or "").strip())
    if m and re.search(r",|&| and |et al", m.group("a")):
        a = m.group("a").strip(" ,;")
        return a[:-1] if a.endswith(".") and not re.search(r"\b[A-Z]\.$", a) else a        # keep the period of an initial ("J.")
    return NA


def _vrprep_rows(root: Path, repo_url, branch) -> list:
    cat = vr.load_catalogue(root)
    catalogued = cat["datasets"] if cat.get("origin") == "harvested" else []   # the offline seed is only a list of names
    by_id, folders = {}, vr.local_folders(root)
    for f in vr.local_files(root):
        by_id.setdefault(f["id"], []).append(f)

    def local(vid):
        files = by_id.get(vid, [])
        paths = [f["path"].relative_to(root).as_posix() for f in files]
        if vid in folders:
            return _tree(f"data/raw/{folders[vid]}", repo_url, branch), paths
        return (_blob(paths[0], repo_url, branch) if paths else NA), paths

    rows, seen = [], set()
    for d in catalogued:
        seen.add(d["vrprep_id"])
        link, paths = local(d["vrprep_id"])
        refs = d.get("references") or []
        texts = [r.get("text", "").strip() for r in refs if r.get("text", "").strip()]
        links = [r.get("url") or NA for r in refs if r.get("text", "").strip()]
        for v in (d.get("variants") or [NA]):
            rows.append({
                "variant_name": vr.norm_variant(v) if v != NA else NA,
                "dataset_name": d["title"],
                "local_source": link,
                "dataset_source": " | ".join(texts) or NA,
                "author_name": " | ".join(_authors_from_reference(t) for t in texts) if texts else NA,
                "cited_source_link": " | ".join(links) or NA,
                "dataset_id": f"VRPREP-{d['vrprep_id']}", "files": paths})
    for vid, by in sorted(by_id.items()):                                       # stored here but not in the catalogue
        if vid in seen:
            continue
        link, paths = local(vid)
        info = vr.parse_folder_name(folders[vid]) if vid in folders else None
        slug = (info or {}).get("slug")
        name = slug.replace("-", " ").strip() if slug else vid
        rows.append({"variant_name": by[0]["variant"], "dataset_name": f"{name} (VRP-REP {vid})", "local_source": link,
                     "dataset_source": NA, "author_name": NA, "cited_source_link": NA,
                     "dataset_id": f"VRPREP-{vid}", "files": paths})
    return rows


def _public_rows(root: Path, repo_url, branch) -> list:
    """Sources listed in acquisition/public_sources.json (stored in their own folder under data/raw)."""
    cfg = root / "acquisition" / "public_sources.json"
    if not cfg.exists():
        return []
    rows = []
    for src in json.loads(cfg.read_text())["sources"]:
        folder = f"data/raw/{src['folder']}"
        files = [p.relative_to(root).as_posix() for p in sorted((root / folder).rglob("*")) if p.is_file() and not p.name.lower().startswith("readme")] \
            if (root / folder).is_dir() else []
        rows.append({"variant_name": src["variant"], "dataset_name": src["name"],
                     "local_source": _tree(folder, repo_url, branch) if files else NA,
                     "dataset_source": _na(src.get("citation")), "author_name": _na(src.get("authors")),
                     "cited_source_link": _na(src.get("cited_source_link")), "dataset_id": src["id"], "files": files})
    return rows


def generated_rows(root=None, repo_url=REPO_URL, branch=BRANCH) -> list:
    root = repo_root(root)
    return _evrp_rows(root, repo_url, branch) + _vrprep_rows(root, repo_url, branch) + _public_rows(root, repo_url, branch)


def _read_csv(path: Path) -> list:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _key(row) -> tuple:
    return (row["variant_name"].strip().lower(), row["dataset_name"].strip().lower())


def build_index(root=None, repo_url=REPO_URL, branch=BRANCH) -> list:
    """Merge generated rows into the existing index without overwriting hand-written cells."""
    root = repo_root(root)
    existing = _read_csv(root / CSV_PATH)
    old_json = {}
    if (root / JSON_PATH).exists():
        old_json = {_key(r): r for r in json.loads((root / JSON_PATH).read_text())}
    gen = {_key(r): r for r in generated_rows(root, repo_url, branch)}
    out, seen = [], set()
    for row in existing:                                           # keep order, keep manual rows, fill NA cells only
        k = _key(row)
        g = gen.get(k)
        merged = {c: _na(row.get(c)) for c in COLUMNS if c != "sl_no"}
        if g:
            for c in COLUMNS[1:]:
                if c == "local_source" or merged[c] == NA:
                    merged[c] = g[c]
            merged.update(dataset_id=g["dataset_id"], files=g["files"])
        else:
            prev = old_json.get(k, {})
            merged.update(dataset_id=prev.get("dataset_id"), files=prev.get("files", []))
            if merged["local_source"] != NA and prev.get("dataset_id"):   # generated dataset that is no longer listed
                pass
        out.append(merged)
        seen.add(k)
    for k, g in gen.items():                                       # new rows go at the end
        if k not in seen:
            out.append({c: g[c] for c in COLUMNS[1:]} | {"dataset_id": g["dataset_id"], "files": g["files"]})
    for i, r in enumerate(out, 1):
        r["sl_no"] = i
        r["file_count"] = len(r.get("files") or [])
    return out


def stats(rows: list) -> dict:
    variants = {r["variant_name"].upper() for r in rows if r["variant_name"] != NA}
    ids = {r.get("dataset_id") or f"manual:{r['dataset_name']}" for r in rows}
    with_files = {r.get("dataset_id") or f"manual:{r['dataset_name']}" for r in rows if r.get("files")}
    files = {f for r in rows for f in (r.get("files") or [])}
    return {"variants": len(variants), "datasets": len(ids), "datasets_with_files": len(with_files), "files": len(files)}


def _badge(label: str, value, color: str, link: str) -> str:
    lab = label.replace("-", "--").replace("_", "__").replace(" ", "_")
    return f"[![{label}: {value}](https://img.shields.io/badge/{lab}-{value}-{color})]({link})"


def _stats_block(s: dict, repo_url=REPO_URL, branch=BRANCH) -> str:
    link = f"{repo_url}/blob/{branch}/data/dataset_index.csv"
    badges = [_badge("total datasets", s["datasets"], "1f6feb", link),
              _badge("problem variants", s["variants"], "8250df", link),
              _badge("stored in repo", s["datasets_with_files"], "2da44e", link),
              _badge("data files", s["files"], "bf8700", link)]
    return f"{STATS_START}\n" + "\n".join(badges) + f"\n{STATS_END}"


def write_index(root=None, repo_url=REPO_URL, branch=BRANCH, update_readme=True) -> dict:
    root = repo_root(root)
    rows = build_index(root, repo_url, branch)
    (root / CSV_PATH).parent.mkdir(parents=True, exist_ok=True)
    with (root / CSV_PATH).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    ordered = [{**{c: r[c] for c in COLUMNS}, "dataset_id": r.get("dataset_id"), "file_count": r["file_count"], "files": r.get("files") or []}
               for r in rows]
    (root / JSON_PATH).write_text(json.dumps(ordered, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    s = stats(rows)
    readme = root / "README.md"
    if update_readme and readme.exists():
        text = readme.read_text(encoding="utf-8")
        if STATS_START in text and STATS_END in text:
            a, b = text.index(STATS_START), text.index(STATS_END) + len(STATS_END)
            readme.write_text(text[:a] + _stats_block(s, repo_url, branch) + text[b:], encoding="utf-8")
    return s
