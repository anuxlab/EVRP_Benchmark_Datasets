"""The main dataset index: columns, NA handling, merge rules, README numbers."""
import csv
import json
import shutil
from pathlib import Path

from evrp_bench import index as ix
from evrp_bench.vrprep import flat_name, folder_name

ROOT = Path(__file__).resolve().parents[1]
XML = "<instance/>"


def make_root(tmp_path, with_raw=True):
    root = tmp_path / "repo"
    (root / "data").mkdir(parents=True)
    shutil.copytree(ROOT / "data/registry", root / "data/registry")
    shutil.copytree(ROOT / "data/vrprep", root / "data/vrprep")
    for f in ("catalogue.json",):
        (root / "data/vrprep" / f).unlink(missing_ok=True)
    if with_raw:
        for sub in ("mavrovouniotis-upload", "mendeley-evrptw"):
            shutil.copytree(ROOT / "data/raw" / sub, root / "data/raw" / sub)
    else:
        (root / "data/raw").mkdir()
    (root / "README.md").write_text(f"# x\n\n{ix.STATS_START}\nold\n{ix.STATS_END}\n\nrest\n")
    return root


def read(root):
    with (root / ix.CSV_PATH).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def harvested(root, datasets):
    (root / "data/vrprep/catalogue.json").write_text(json.dumps({"origin": "harvested", "datasets": datasets}))


def put(root, variant, vid, name, slug="", flat=False):
    (root / "data/raw").mkdir(parents=True, exist_ok=True)
    if flat:
        (root / "data/raw" / flat_name(variant, vid, name, "xml")).write_text(XML)
        return
    folder = root / "data/raw" / folder_name(variant, vid, slug)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.xml").write_text(XML)


# ---------------------------------------------------------------- the committed index
def test_committed_index_has_the_requested_columns_and_no_empty_cells():
    rows = read(ROOT)
    assert list(rows[0]) == ix.COLUMNS == ["sl_no", "variant_name", "dataset_name", "local_source", "dataset_source", "author_name", "cited_source_link"]
    assert [int(r["sl_no"]) for r in rows] == list(range(1, len(rows) + 1))
    for r in rows:
        assert all(v.strip() for v in r.values()), r                          # unknown = NA, never blank
        assert r["local_source"] == "NA" or r["local_source"].startswith(ix.REPO_URL + "/")
    js = json.loads((ROOT / ix.JSON_PATH).read_text())
    assert [r["sl_no"] for r in js] == [int(r["sl_no"]) for r in rows]
    assert all({"dataset_id", "file_count", "files"} <= set(r) for r in js)
    assert all(r["file_count"] == len(r["files"]) for r in js)


# ---------------------------------------------------------------- rows from the EVRP registry
def test_evrp_rows_link_to_the_exact_folder_or_say_na(tmp_path):
    root = make_root(tmp_path)
    ix.write_index(root)
    rows = {r["dataset_name"]: r for r in read(root)}
    schneider = next(r for n, r in rows.items() if n.startswith("Schneider"))
    assert schneider["variant_name"] == "E-VRPTW"
    assert schneider["local_source"] == f"{ix.REPO_URL}/tree/main/data/raw/mendeley-evrptw/evrptw_instances"
    assert "Schneider" in schneider["author_name"] and schneider["cited_source_link"].startswith("http")
    nl = next(r for n, r in rows.items() if "nonlinear" in n.lower())
    assert nl["local_source"] == "NA"                                              # catalogued, no files here
    js = json.loads((root / ix.JSON_PATH).read_text())
    assert sum(r["file_count"] for r in js) == 109                                  # readme.txt and metadata files are not data


def test_missing_information_is_na(tmp_path):
    root = make_root(tmp_path, with_raw=False)
    ix.write_index(root)
    rows = read(root)
    assert any(r["dataset_source"] == "NA" and r["author_name"] == "NA" and r["cited_source_link"] == "NA" for r in rows)
    assert all(r["local_source"] == "NA" for r in rows)


# ---------------------------------------------------------------- VRP-REP rows
def test_vrprep_rows_per_variant_with_link_to_the_dataset_folder(tmp_path):
    root = make_root(tmp_path, with_raw=False)
    harvested(root, [
        {"vrprep_id": "2014-0001", "title": "Augerat set A", "variants": ["cvrp", "vrptw"],
         "references": [{"text": "Augerat, P., Belenguer, J. (1995) Computational results", "url": "https://x.org/ref/1", "doi": None}]},
        {"vrprep_id": "2014-0002", "title": "No info set", "variants": [], "references": []}])
    put(root, "CVRP", "2014-0001", "A-n32", slug="Augerat set A")
    put(root, "CVRP", "2014-0001", "A-n33", slug="Augerat set A")
    ix.write_index(root)
    rows = [r for r in read(root) if r["dataset_name"] in ("Augerat set A", "No info set")]
    assert [(r["variant_name"], r["dataset_name"]) for r in rows] == [("CVRP", "Augerat set A"), ("VRPTW", "Augerat set A"), ("NA", "No info set")]
    a = rows[0]
    assert a["local_source"] == f"{ix.REPO_URL}/tree/main/data/raw/VRPREP_CVRP_2014-0001_augerat-set-a"       # the dataset's folder
    assert a["author_name"] == "Augerat, P., Belenguer, J." and a["cited_source_link"] == "https://x.org/ref/1"
    assert rows[2]["local_source"] == "NA" and rows[2]["dataset_source"] == "NA" and rows[2]["author_name"] == "NA"
    js = [r for r in json.loads((root / ix.JSON_PATH).read_text()) if r["dataset_id"] == "VRPREP-2014-0001"]
    assert js[0]["file_count"] == 2 and js[0]["files"][0].startswith("data/raw/VRPREP_CVRP_2014-0001_augerat-set-a/")


def test_offline_seed_catalogue_adds_no_rows(tmp_path):
    root = make_root(tmp_path, with_raw=False)
    ix.write_index(root)
    assert len(read(root)) == 15 and not any(r["dataset_id"] and r["dataset_id"].startswith("VRPREP") for r in json.loads((root / ix.JSON_PATH).read_text()))


# ---------------------------------------------------------------- merge rules: hand edits are safe
def test_hand_edits_survive_and_only_na_cells_are_filled(tmp_path):
    root = make_root(tmp_path, with_raw=False)
    ix.write_index(root)
    rows = read(root)
    target = next(r for r in rows if r["dataset_name"].startswith("Schneider"))
    target["author_name"] = "Hand Typed Author"                                   # a correction by the maintainer
    target["dataset_source"] = "NA"                                                  # asked to be filled again
    rows.append({"sl_no": "99", "variant_name": "My variant", "dataset_name": "My own dataset", "local_source": "https://example.org/mine",
                 "dataset_source": "NA", "author_name": "NA", "cited_source_link": "NA"})
    with (root / ix.CSV_PATH).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=ix.COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for sub in ("mendeley-evrptw", "mavrovouniotis-upload"):                       # data appears later
        shutil.copytree(ROOT / "data/raw" / sub, root / "data/raw" / sub)
    ix.write_index(root)
    after = read(root)
    s = next(r for r in after if r["dataset_name"].startswith("Schneider"))
    assert s["author_name"] == "Hand Typed Author"                                    # not overwritten
    assert s["dataset_source"] != "NA" and "Transportation Science" in s["dataset_source"]   # NA cell filled
    assert s["local_source"].endswith("evrptw_instances")                              # state-derived cell always refreshed
    mine = after[-1]
    assert mine["dataset_name"] == "My own dataset" and mine["local_source"] == "https://example.org/mine"   # manual row kept
    assert [int(r["sl_no"]) for r in after] == list(range(1, len(after) + 1))          # renumbered
    again = (root / ix.CSV_PATH).read_text()
    ix.write_index(root)
    assert (root / ix.CSV_PATH).read_text() == again                                    # idempotent


def test_new_catalogue_datasets_are_appended(tmp_path):
    root = make_root(tmp_path, with_raw=False)
    ix.write_index(root)
    n = len(read(root))
    harvested(root, [{"vrprep_id": "2015-0001", "title": "Later set", "variants": ["mdvrp"], "references": []}])
    ix.write_index(root)
    rows = read(root)
    assert len(rows) == n + 1 and rows[-1]["dataset_name"] == "Later set" and rows[-1]["variant_name"] == "MDVRP"


def test_datasets_stored_but_missing_from_the_catalogue_still_get_rows(tmp_path):
    root = make_root(tmp_path, with_raw=False)
    harvested(root, [{"vrprep_id": "2014-0001", "title": "Known", "variants": ["cvrp"], "references": []}])
    put(root, "VRPTW", "2015-0009", "x1", slug="Solomon 100")                              # on disk, not in the catalogue
    put(root, "CVRP", "2016-0001", "legacy", flat=True)                                    # earlier layout: file directly in data/raw
    ix.write_index(root)
    rows = {r["dataset_name"]: r for r in read(root)}
    solomon = rows["solomon 100 (VRP-REP 2015-0009)"]
    assert solomon["variant_name"] == "VRPTW" and solomon["local_source"].endswith("/tree/main/data/raw/VRPREP_VRPTW_2015-0009_solomon-100")
    legacy = rows["2016-0001 (VRP-REP 2016-0001)"]
    assert legacy["local_source"].endswith("/blob/main/data/raw/VRPREP_CVRP_2016-0001_legacy.xml")
    assert rows["Known"]["local_source"] == "NA"


# ---------------------------------------------------------------- public sources
def test_public_sources_become_rows_with_folder_links(tmp_path):
    root = make_root(tmp_path, with_raw=False)
    (root / "acquisition").mkdir()
    shutil.copy(ROOT / "acquisition/public_sources.json", root / "acquisition/public_sources.json")
    ix.write_index(root)
    rows = {r["dataset_name"]: r for r in read(root)}
    cvrp = next(r for n, r in rows.items() if n.startswith("CVRPLIB - capacitated"))
    assert cvrp["variant_name"] == "CVRP" and cvrp["local_source"] == "NA" and "Uchoa" in cvrp["author_name"]
    assert cvrp["cited_source_link"] == "https://doi.org/10.1016/j.ejor.2016.08.012"
    vrptw = next(r for n, r in rows.items() if n.startswith("CVRPLIB - VRP with time"))
    assert vrptw["author_name"] == "NA"
    f = root / "data/raw/EURO-NeurIPS-2022_VRPTW"
    f.mkdir()
    (f / "inst1.txt").write_text("x")
    ix.write_index(root)
    row = next(r for r in read(root) if r["dataset_name"].startswith("EURO Meets NeurIPS"))
    assert row["local_source"] == f"{ix.REPO_URL}/tree/main/data/raw/EURO-NeurIPS-2022_VRPTW"


# ---------------------------------------------------------------- README badges
def test_readme_badges_are_refreshed_between_the_markers(tmp_path):
    root = make_root(tmp_path)
    s = ix.write_index(root)
    text = (root / "README.md").read_text()
    assert text.startswith("# x") and text.rstrip().endswith("rest") and "old" not in text
    assert f"img.shields.io/badge/total_datasets-{s['datasets']}-" in text and f"data_files-{s['files']}-" in text
    assert "problem_variants-" in text and "stored_in_repo-2-" in text and "dataset_index.csv" in text
    assert s["datasets"] == 15 and s["datasets_with_files"] == 2 and s["files"] == 109



# ------------------------------------------- datasets that share a variant and a placeholder title (the 72-row bug)
def _item(vid, variant, slug, ref):
    return {"vrprep_id": vid, "title": "Dataset", "variants": [variant], "download_urls": [f"https://www.vrp-rep.org/datasets/download/{slug}.zip"],
            "references": [{"text": ref, "url": "https://x/r"}], "status": "catalogued"}


def test_datasets_with_the_same_variant_and_placeholder_title_keep_one_row_each(tmp_path):
    root = make_root(tmp_path, with_raw=False)
    harvested(root, [_item("2014-0001", "cvrp", "augerat-1995-set-b", "Augerat 1995 | Approche"),
                     _item("2014-0002", "cvrp", "augerat-1995-set-p", "Augerat 1995 | Approche"),
                     _item("2014-0003", "cvrp", "christofides-et-al-1979", "Christofides, N., Mingozzi, A. and Toth, P. (1979) | The vehicle routing problem")])
    for vid, slug in (("2014-0001", "x"), ("2014-0002", "x"), ("2014-0003", "x")):
        put(root, "CVRP", vid, "i1", slug)
    ix.write_index(root)
    rows = [r for r in read(root) if r["variant_name"] == "CVRP"]
    assert len(rows) == 3
    assert [r["dataset_name"] for r in rows] == ["Augerat 1995 Set B", "Augerat 1995 Set P", "Christofides et al. 1979"]
    assert len({r["local_source"] for r in rows}) == 3


def test_an_index_made_by_the_old_code_is_repaired_without_losing_hand_edits(tmp_path):
    root = make_root(tmp_path, with_raw=False)
    harvested(root, [_item("2014-0001", "cvrp", "augerat-1995-set-b", "Augerat 1995 | x"), _item("2014-0002", "cvrp", "augerat-1995-set-p", "Augerat 1995 | x")])
    put(root, "CVRP", "2014-0001", "i1", "dataset")
    put(root, "CVRP", "2014-0002", "i1", "dataset")
    ix.write_index(root)
    rows = read(root)
    old = [r for r in rows if r["variant_name"] == "CVRP"]
    # simulate the old merged state: one row named "Dataset" that points at the last dataset, plus a hand-edited author
    for r in old:
        r["dataset_name"] = "Dataset"
    keep = [r for r in rows if r["variant_name"] != "CVRP"] + [old[-1] | {"author_name": "Hand Edited"}]
    for i, r in enumerate(keep, 1):
        r["sl_no"] = str(i)
    js = json.loads((root / ix.JSON_PATH).read_text())
    cvrp_json = [r for r in js if r["variant_name"] == "CVRP"][-1]
    other = [r for r in js if r["variant_name"] != "CVRP"]
    merged_json = [{**r, "sl_no": i} for i, r in enumerate(other + [{**cvrp_json, "dataset_name": "Dataset"}], 1)]
    (root / ix.JSON_PATH).write_text(json.dumps(merged_json))
    with (root / ix.CSV_PATH).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=ix.COLUMNS, extrasaction="ignore", lineterminator="\n")
        w.writeheader(); w.writerows(keep)
    ix.write_index(root)
    fixed = [r for r in read(root) if r["variant_name"] == "CVRP"]
    assert sorted(r["dataset_name"] for r in fixed) == ["Augerat 1995 Set B", "Augerat 1995 Set P"]
    assert [r["author_name"] for r in fixed if r["dataset_name"].endswith("Set P")] == ["Hand Edited"]


def test_raw_readme_is_generated_from_the_index_and_check_detects_drift(tmp_path):
    root = make_root(tmp_path)
    harvested(root, [_item("2014-0001", "cvrp", "augerat-1995-set-b", "Augerat 1995 | x")])
    put(root, "CVRP", "2014-0001", "i1", "augerat-1995-set-b")
    assert ix.check_index(root)                                       # nothing written yet
    ix.write_index(root)
    assert ix.check_index(root) == []
    text = (root / ix.RAW_README).read_text()
    assert text.startswith("# Raw data") and "| sl_no | variant_name | dataset_name |" in text
    assert "(VRPREP_CVRP_2014-0001_augerat-1995-set-b/)" in text       # relative link inside data/raw
    assert "index rows" in (root / "README.md").read_text()
    (root / ix.RAW_README).write_text("hand edited\n")
    assert any("data/raw/README.md" in p for p in ix.check_index(root))



def test_public_sources_that_fill_a_registry_dataset_get_no_row_of_their_own_and_stale_rows_disappear(tmp_path):
    root = make_root(tmp_path, with_raw=False)
    (root / "acquisition").mkdir(exist_ok=True)
    cfg = root / "acquisition" / "public_sources.json"
    base = {"variant": "CVRP", "folder": "F1", "adapter": "files", "authors": "A", "citation": "C", "cited_source_link": "http://x", "source_url": "http://x"}
    cfg.write_text(json.dumps({"sources": [{"id": "PUB-A", "name": "Alpha", **base}, {"id": "PUB-B", "name": "Beta", **{**base, "folder": "F2"}}]}))
    ix.write_index(root)
    assert {r["dataset_name"] for r in read(root)} >= {"Alpha", "Beta"}
    # PUB-B is removed, PUB-A now fills a registry dataset: neither keeps a row, the others stay
    cfg.write_text(json.dumps({"sources": [{"id": "PUB-A", "name": "Alpha", "registry_id": "EVRP-001", **base}]}))
    before = len(read(root))
    ix.write_index(root)
    names = {r["dataset_name"] for r in read(root)}
    assert "Alpha" not in names and "Beta" not in names and len(read(root)) == before - 2
