# Changelog

## 0.11.7 — 2026-12-13

Based on the second `try` run (44 sources in 28 minutes: **36 stored, 8 failed; 5,389 files and 1.2 GB pushed in 4 commits, remote verified**). New in the repository from that run: CVRPLIB, OR-Library, Gehring & Homberger, Li & Lim, DIMACS 2021, UNICAMP G-VRP, the Málaga NEO library (8 families), Amazon Last Mile (933 MB on disk, 3 big files split), and the EV datasets EVRP-005, 007, 008, 009, 010, 012, 015, 051 and the ESOGU set.

- **Fixes of the 8 failures:** links with spaces are percent-encoded (MDPLIB `mmdp instances.zip`); TSPLIB uses the index pages `tsp/tspindex.html`, `atsp/`, `sop/`, `cvrp/` (the plain directories answer 404) and the Hamiltonian cycle set was added (PUB-060); E-ADARP is now read from its new home at TU Wien (the EPFL address is gone); Dryad (401), the Froger page (JavaScript) and the Sassi record (paper only) are listed only.
- **Tidy-up after extraction:** the run showed extraction leftovers in the stored folders (the archive next to its extracted copy, `.extracted` markers, `desktop.ini`). Downloads are now tidied before storing: markers and extracted archives removed, the `X_contents/X/` folder flattened, junk dropped, and **RAR/7z archives extracted** (needs `7z`; the workflow installs `p7zip-full` when missing, otherwise the archive is kept and a warning says so). The same tidy runs over `data/raw` at the end of every download, so the leftovers already in the repository disappear with the next run (and the two `.rar` files of PUB-049 and PUB-053 get extracted).
- **13 new sources from the TU Wien AC group instances page** (direct links): EV fleet charging and allocation (EVFCAP), EV charging scheduling with SOC-dependent power, battery swapping station location, dial-a-ride, periodic VRP with time windows, larger PVRP/PTSP, VRP with compartments, competitive facility location, home-healthcare scheduling, GVRP with stochastic demands, bike-sharing rebalancing, security-control districting and routing, service point distribution; plus the new dataset of electric autonomous dial-a-ride instances with energy communities and tariffs (listed only). Tar archives of every kind (`.tar.xz`, `.tar.lzma`, `.tar.bz2`, `.tgz`) are extracted.
- The commit step now reports the MB of added data correctly (it printed 0 for names with spaces).
- Tests: 138. None of the new download paths has run live yet.

## 0.11.6 — 2026-12-12

Based on the first `try` run (26 sources: 11 stored, 15 failed; 1,345 new files committed and the remote verified).

- **Fixes for the failures of that run:** Li & Lim (PUB-006 to 011) now read the `.txt` instance files listed on each SINTEF page; TSPLIB (PUB-018 to 021) uses `https://` (the `http://` address timed out from GitHub runners); OR-Library capacitated location (PUB-023) lists its 43 files by name; MDPLIB (PUB-005) uses the page's "MMDP instances" link; PUB-002 (vrplib, dead host) and PUB-025 (Felipe page gone) are listed only. The Felipe instances are already stored from VRP-REP (2018-0004). PUB-026 is described correctly now (Andrade and Usberti instances without the consecutive-station restriction).
- **Amazon (PUB-012):** the S3 adapter logs the size of every sub-folder and the largest files before it decides; `max_total_mb` is 3500 (the bucket holds 3,184 MB).
- **23 new sources (59 in all):** the eight instance families of the Malaga NEO library (CVRP, CVRPTW with Breedam, Cordeau, Solomon and Russell, CVRPPDTW, MDVRP, MDVRPTW, PVRP, PVRPTW, VRPPD; PUB-037 to 044); the EV datasets of the registry that were not stored yet, through new **Zenodo, Mendeley Data and Dryad adapters** that need no account (EVRP-005, 007, 008, 009, 010, 011, 012, 015; they fill the registry folders and have no extra index row); the ESOGU EVRPTW set; the Bongiovanni electric dial-a-ride instances; the Froger capacitated-stations instances (EVRP-004); a Zenodo mixed-fleet record; and three trip-data sources listed only (Uber GPS, NYC TLC, Didi).
- Index: sources with `registry_id` get no row of their own; rows of removed sources disappear; more data file types are recognised (`.xlsx`, `.xls`, `.tsv`, `.atsp`, `.sop`, `.tour`, `.dzn`). `page_files` can exclude links (`exclude`).
- Tests: 131. None of the new download paths has run live yet.

## 0.11.5 — 2026-12-12

Logging of the **Public datasets** workflow (and of the commit step used by all data workflows), so a run can be understood and a failure fixed from its log and artifact alone.

- **Console log** (`runner-logs/public.log`): one line `HH:MM:SS +seconds LEVEL [PUB-nnn] message`. A run header (package version, commit, Python, OS, CPUs, memory, free disk, git and AWS CLI versions, `data/raw` size before the run, GitHub run data, options), a table of the selected sources (adapter, verified, limit, already stored files), then for every source: its settings, every HTTP request and download (URL, bytes, seconds, MB/s, sha256), what a page contained (links found, links matching), git and S3 details (commit, object count, size), the download phase, every large file (gzip/split) and the storage result (files, MB, largest files), and `END` with timing and HTTP counts. Failures are logged with the phase (download or store), the traceback, **what the server really answers** for the failing URL (an extra small request: status, redirect target, type, first bytes) and a **plain next step** (`hint:`). Sections are folded in the Actions UI and failures/timeouts become annotations on the run page.
- **Machine-readable files** in the artifact: `public-sources-results.json` (per source: settings, timings, HTTP counts by status, bytes, every stored file with size, sha256 and storage action, traceback, diagnosis, hint), `runner-logs/public-events.jsonl` (one JSON line per event: `jq 'select(.source=="PUB-005")'`), and `public-debug/<id>/` (the page that had no matching link, HTML answers, traceback, server diagnosis). The report has timings, MB, HTTP ok/failed counts, the next step for each failed source and where to look.
- **Workflow:** new overview step (inputs, machine, checkout, all sources), a step that shows what the download changed (changed paths, folder sizes, staging size), an index freshness check, and the artifact now includes results, events and evidence.
- **Commit step** (`scripts/commit_chunks.sh`): prints what changed (added/modified/deleted, top folders, MB), each chunk commit, each push with its time, and checks that the remote branch is at the pushed commit; a summary line goes to the run page. New module `scripts/runlog.py`.
- Fixed while testing: `urllib` errors from file downloads now count as HTTP failures by status.
- Tests: 125.

## 0.11.4 — 2026-12-12

Based on the first `try` run of the Public datasets workflow: it hit the 2-hour job limit and was cancelled. The log was empty (Python output is buffered behind `tee`) and the report is only written at the end, so nothing showed which source was slow, and nothing was kept.

- **Every source has a time limit** (`--source-minutes`, workflow input `source_minutes`, default 15; a source can set `time_limit_min`, the Amazon source has 45) and the whole run has a budget (`--budget-minutes 95`): sources that do not fit are recorded as `not attempted` and the run ends normally. The limit also stops adapters that swallow errors in loops (`SourceTimeout` is a `BaseException`) and kills a running `git clone` or `aws s3 sync`. Nothing of a timed-out source is stored.
- **Progress and survivable output:** `python -u`, a timestamped line per source (`[3/29] PUB-005 ... stored in 41 s`), and the report is rewritten after every source. The index refresh, the artifact upload and the commit step now run even when the download step fails or times out (step limit 105 min, job limit 120), so finished sources are committed.
- **CVRPLIB by id** no longer accepts any answer as an instance: an HTML page or an empty body counts as a miss (a site that answers 200 for unknown ids would have kept the 2,000-id loop running for about an hour). Requests time out after 20 s.
- Tests: 119.

## 0.11.3 — 2026-12-11

- **Public sources: 15 to 36 entries, 29 of them with an automatic download path** (10 more are listed only). New adapters: `page_files` (every file or zip linked from a page that matches a pattern; zips are extracted), `s3_public` (public S3 bucket without an account, size measured first and capped by `max_total_mb`) and `git` can now take a whole repository filtered by file extension (`path: "."`, `include_ext`).
- **New sources:** Gehring & Homberger VRPTW 200-1000 customers (SINTEF), TSPLIB95 (TSP, ATSP, SOP, CVRP), OR-Library (Christofides CVRP, capacitated warehouse location), the DIMACS 2021 CVRP instances (GitHub mirror), Felipe et al. EV routing with multiple recharging technologies (UCM), the G-VRP instances (UNICAMP), the Amazon Last Mile dataset (now through `s3_public`). Li & Lim PDPTW now reads the per-size SINTEF pages. Listed only, with citation: Cordeau DARP, Prodhon LRP, Archetti IRP, CARPLIB, CVRPLIB XML100 and XL, ACN-Data EV charging, Keskin & Çatay and Hiermann et al. EV routing instances, RL4CO / RouteFinder.
- **Public datasets workflow: `try`** runs every automatically downloadable source, verified or not. A failing source is reported and does not stop the others.
- None of the new download paths has been run live yet; citations of the listed-only entries are written from memory and must be confirmed. `docs/DATA_SOURCES.md` has the full table (generated from the JSON).
- Tests: 116 (`evrp fetch` now counts only datasets that have files).

## 0.11.2 — 2026-12-11

Based on the first `organize` run (it renamed the 94 folders and produced the expected index, but pushed nothing while the step showed green) and the second Public datasets run (index refreshed and pushed; PUB-003 stored again, unchanged).

- **Fix: data workflows could finish green without pushing.** The chunked commit step ran `git pull --rebase` while later chunks were still uncommitted; Git refuses to rebase with unstaged changes, the retry loop swallowed the error, and the five local commits never reached the repository. This only showed with renames (tracked deletions); earlier runs added files only. Also, `git diff --name-only` lists only the new name of a renamed file, so the old paths were never staged. New `scripts/commit_chunks.sh` commits every chunk first (with `--no-renames`), then pulls and pushes the commits one by one, and **exits 1 when nothing could be pushed**. `vrprep-acquisition.yml`, `public-datasets.yml` and `dataset-acquisition.yml` use it. Tested against local bare repositories (rename in chunks, a commit made on the remote meanwhile, nothing to commit, unreachable remote) and rehearsed on the real repository history (94 renamed folders, 10 chunk commits, 6,824 files kept).
- Tests: 112.

## 0.11.1 — 2026-12-11

- **No dataset is stored incompletely any more.** Files above the size limit used to be skipped (default 10 MB; on your real data that limit would have cut 26 files in 6 datasets, 59% of the data). Now `--max-file-mb` (default **50**) means "store gzip-compressed": `name.xml` becomes `name.xml.gz` (lossless, deterministic bytes). If the compressed file is still above `--part-mb` (default 90, GitHub rejects 100 MB) it is split into `name.xml.gz.part001`, `.part002`, ... The new module `evrp_bench.storage` reads all three forms; `vrprep.read_instance` and `vrprep.local_files` use it (the instance keeps its original name and `xml` extension, a split file counts once in the index). Both the VRP-REP and the Public datasets workflow use it; the run report lists every compressed file ("Large files stored compressed"). Very large XML is checked as a stream instead of being loaded into memory.
- Files already in the repository are not touched (compressing them would not shrink the Git history).
- Workflow input `max_file_mb` now defaults to 50. Tests: 108.

## 0.11.0 — 2026-12-11

Based on the first full VRP-REP run (94 of 94 datasets stored, 6,824 files, all present on disk) and the first Public datasets run.

- **Fix: the index lost datasets.** Rows were matched by (variant, dataset name) and every VRP-REP item page is titled "Dataset", so datasets of the same variant overwrote each other: 94 datasets appeared as 52 rows (72 datasets, 4,926 files) although all files were stored. Rows are now matched by (variant, dataset id); an index written by the old code is repaired in place (hand-edited cells are kept, the placeholder name "Dataset" is replaced). On the real repository state this gives 121 datasets in 129 rows, 97 stored, 7,398 data files.
- **Readable dataset names.** `vrprep.better_title` takes the name from the page `<title>`, the download file name or the first reference (for example "Montoya et al. 2017"). The harvester uses it, and `organize` now also renames `VRPREP_<V>_<id>_dataset` folders to `VRPREP_<V>_<id>_<readable-name>` and writes the titles into `data/vrprep/catalogue.json` (files are only moved).
- **README badges**: "total datasets" counts distinct datasets, the new "index rows" badge counts rows of `data/dataset_index.csv` (one per dataset and variant), so the two numbers no longer look like a mismatch.
- **`data/raw/README.md` is generated from the index** by `evrp index --write` (all index columns, folder links relative to `data/raw`).
- **`evrp index --check`** exits 1 when the index, the README badges or `data/raw/README.md` are out of date.
- **Public sources**: new adapters `cvrplib_site` (CVRPLIB by instance id; vrplib 1.3.0 uses the old CVRPLIB host and fails with 404) and `manual` (listed in the index, never downloaded). New entries: Li & Lim PDPTW 100-1000 task sets (PUB-006 to PUB-011, SINTEF TOP) and the 2021 Amazon Last Mile Routing Research Challenge dataset (PUB-012, CC BY-NC 4.0, listed only). PUB-001/002 are now marked unverified. None of the new access paths has been run live yet.
- `CITATION.cff`: `cff-version` corrected to 1.2.0.
- Tests: 102 (97 + 5 new) pass against the real repository state.

## 0.10.0 — 2026-12-04

- **One folder per dataset again.** VRP-REP datasets are stored as `data/raw/VRPREP_<VARIANT>_<vrprep-id>_<slug>/<file>`, like the other datasets, instead of loose files in `data/raw/`. The reader still recognises loose files from earlier versions.
- **New workflow mode `organize`** (VRP-REP data): moves files stored by earlier versions - loose in `data/raw/` or in the older `data/raw/vrp-rep/...` tree - into dataset folders without downloading anything again, removes the extra metadata files of those layouts, refreshes the index and commits. It replaces the `flatten` mode. `docs/MAINTENANCE.md` also has tested commands for removing the earlier chunked data commits from the branch history, and the safer revert alternative.
- **Index**: VRP-REP rows now link to the dataset's folder; datasets that are stored in the repository but missing from the catalogue also get a row; the README numbers became **count badges** (total datasets, problem variants, stored in repo, data files) refreshed together with the index. Rows for the public sources below are included.
- **Public datasets workflow** and `acquisition/public_sources.json`: CVRPLIB (CVRP and VRPTW sets, through the `vrplib` package), the EURO Meets NeurIPS 2022 real-world instances (Git), OR-Library p-median (numbered files) and MDPLIB 2.0 dispersion instances (link on a page). Adapters `vrplib`, `git`, `files`, `zip`, `page_links`; files above the size limit are skipped; results go into the same index. Sources marked unverified run only when named. `docs/DATA_SOURCES.md` lists these and further public sources worth adding.
- **README rewritten**: the pull-request check badge is gone, replaced by the count badges; clearer structure (quick start, the index, variants, sources, layout, work done, goals, contributing, maintainers, licences).
- **Contributing**: tested commands for working without downloading the datasets (partial clone and sparse checkout, adding a single dataset folder on demand, commit and push, forks), and the web-editor route.
- Tests: 97 in the supplied snapshot.


## 0.9.0 — 2026-12-03

- **Main dataset index**: `data/dataset_index.csv` (and `.json`) with the columns `sl_no, variant_name, dataset_name, local_source, dataset_source, author_name, cited_source_link`; unknown values are `NA`. `local_source` links to the exact folder or file in the repository. Built from the registry and the VRP-REP catalogue by `evrp index --write`, which never overwrites hand-edited cells (it only fills `NA`), keeps hand-added rows and refreshes the numbers in the README. The data workflows run it before they commit.
- **README rewritten** for newcomers: numbers, quick start, how to read the index, finding data by variant, what exists, work done, goals, contributing.
- **pip package**: `evrp-benchmark-datasets` (import `evrp_bench`, command `evrp`, no dependencies, version read from `VERSION`). New `evrp fetch` downloads datasets from GitHub into a local folder (`$EVRP_DATA_HOME` or the user cache); all commands then work on that folder like in a checkout. `evrp --version`.
- **Release workflow** `release.yml` for PyPI / TestPyPI: manual trigger only, owner-only, approval through GitHub Environments, Trusted Publishing (no stored tokens), tests and `twine check` before upload. `tests/test_packaging.py` fails if an automatic trigger or a stored token is added. Guide: `docs/RELEASING.md`.
- **Contributing**: rewritten `CONTRIBUTING.md` with a no-technical-skills route (Discussions / issues), developer guide and an ideas list; new issue forms (correction, idea) and a Discussions link in the issue chooser. Operational documentation moved to `docs/WORKFLOWS.md`.
- Tests: 86 in the supplied snapshot.


## 0.8.0 — 2026-12-02

Simplification requested after the first real data run, plus the CI fix.

- **Flat storage.** VRP-REP files now go directly into `data/raw/` as `VRPREP_<VARIANT>_<vrprep-id>_<name>.<ext>`: no sub-folders, no `SOURCE.json`, no notice / licence-review / citation / inventory files. `data/raw/README.md` is a hand-filled table (serial number, dataset name, variant, source); the run summary prints rows you can paste into it.
- **No pull requests.** `vrprep-acquisition.yml` and `dataset-acquisition.yml` commit and push directly to the branch they were started on (VRP-REP data in chunks of at most 1,500 files per push).
- **Only the size rule remains:** files above `--max-file-mb` (default 10) are skipped and listed in the run summary. The licence gate, per-dataset cap, run budget, `ingest` mode and attribution files were removed; private VRP-REP datasets are still never fetched.
- **`flatten` mode** migrates the nested layout from 0.6/0.7 into flat files and deletes its extra metadata files; run it once.
- **Fix: PR checks failed (5 tests).** (1) The corpus lock pinned the VRP-REP files, whose hashes changed after git normalised line endings ("SHA-256 mismatch" on every file); VRP-REP files are no longer part of `data/evrp.lock.json` and `verify` ignores the old `vrprep_instances` section. (2) Four tests copied the real, now harvested, `data/vrprep/catalogue.json` and therefore expected a clean repository; every VRP-REP test now starts from a temporary repository without it.
- Tests: 69 in the supplied snapshot.


## 0.7.1 — 2026-12-02

- **Fix: `vrprep-acquisition.yml` failed at startup** ("'licence_policy' is already defined" and five more): the licence-policy / size inputs, their environment variables and one command-line line had been added twice. Duplicates removed.
- New `tests/test_workflows.py`: scans every workflow for duplicate keys (GitHub rejects them; PyYAML silently keeps the last one, which is why a plain YAML parse had not caught it) and checks the detector reproduces the exact error GitHub reported.


## 0.7.0 — 2026-12-02

Based on the first full live run: browser downloads worked for 94 of 95 VRP-REP datasets and the XML validated, but every dataset was held back because no licence was detected, so only the catalogue JSON reached the repository.

- **Files are now stored.** New default `--licence-policy public-visibility`: datasets VRP-REP lists as public are fetched and stored (its FAQ: public datasets can be viewed and downloaded by any visitor). Datasets marked *private* are never fetched. `strict` keeps the old behaviour (open licence required). Licence status found on each page is still recorded in `SOURCE.json` and `data/vrprep/LICENCE_REVIEW.csv`.
- **Size limits instead of all-or-nothing:** `--max-file-mb` (default 10) skips individual large files, `--max-dataset-mb` (100) caps a dataset, `--max-run-mb` (600) defers further datasets so a PR stays reviewable; skipped files are listed in `SOURCE.json` (`skipped_files`, `complete`) and the dataset is marked `stored_partial`. Re-run to continue with deferred datasets.
- Licence, variants and references are read from the rendered page when the static page lacks them; non-dataset ids such as `2012-2013` (found in page text) are no longer catalogued.
- Attribution files are generated automatically (`NOTICE.md`, `data/vrprep/CITATIONS.md`, `evrp vrprep cite <id>`); curating citations is left for later.
- **Fix: PR validation failed** (`runner-logs/install.txt: No such file or directory`) because the workflow created its log folders before checkout wiped the workspace; the order is fixed.
- Workflow: one-click inputs (`licence_policy`, `max_file_mb`, `max_run_mb`), Playwright installed without the slow font packages.
- Tests: 73 in the supplied snapshot; one test that read the real repo catalogue now uses a temporary root so it stays valid after the harvested catalogue is merged.


## 0.6.3 — 2026-12-01

Result of the first successful live discovery (95 datasets found, item pages reachable) and the first download attempt (all 94 requests answered HTTP 401).

- **Downloads can use the browser.** HTTP is tried first with browser-like headers, the item page's session cookies and a Referer (ranked candidate links, at most three). If that fails and `--render` is on, a Chromium session opens the item page and clicks its own *Download* control, so any token or JavaScript the site needs is supplied by the browser. Tested against a local mock site whose file endpoint answers 401 unless a JavaScript-fetched bearer token is sent.
- **Every attempt is recorded** in `acquisition-staging/vrprep/results.json` (URL, HTTP status, `WWW-Authenticate` / `Location` / `Content-Type`, body snippet) and the report says so when nothing was stored.
- **Fail fast:** a batch stops after 5 consecutive failed datasets (`--abort-after`) instead of repeating the same refusal for every dataset.
- **New `ingest` mode** for archives you download yourself, for example when the site requires a login (the harvester does not try to bypass a login). Put `<vrprep-id>.zip` files in `data/vrprep/manual/` and run the workflow with `mode=ingest`; archives go through the same safe extraction, XML validation, licence gate and variant-based storage. `--licence-confirmed` records that the operator checked the licence.
- Licences are now also detected from Creative Commons badge links (`creativecommons.org/licenses/...`), not only from page text (the first run classified all 95 datasets as `unknown`).
- A batch that only stages datasets for licence review no longer exits with an error; failures and refusals still do. The report is also written to the job summary.
- Tests: 66 in the supplied snapshot, including a real-Chromium test (skipped automatically when Playwright is not installed).


## 0.6.2 — 2026-12-01

- **Fix: harvester crashed on the Python 3.11 runner** (`SyntaxError: f-string expression part cannot include a backslash`, `scripts/vrprep_harvest.py` line 275). The code had been written and tested on a newer Python that accepts it; the CI runners use 3.11. Fixed, and guarded by `tests/test_python_compat.py` (detects f-string constructs that only Python >= 3.12 accepts) plus a `compileall` step at the start of the VRP-REP workflow so such an error fails fast with a clear message.
- `download` mode now runs `discover` automatically when the catalogue is still the offline seed, so a first run no longer requires a separate step; the discovery report is saved as `vrprep-report.discover.md` and the catalogue refresh is included in the PR.
- Tests: 61 in the supplied snapshot.


## 0.6.1 — 2026-12-01

- **VRP-REP discovery hardened after the first live run** (Playwright rendered the pages but found no dataset links, so nothing was catalogued). Discovery now:
  - records a `vrprep-debug/` bundle (HTTP status, title, anchor count and blocked-page hints per request; static and rendered HTML; screenshots; every network response seen while rendering) uploaded with the workflow artifact;
  - extracts dataset ids (`YYYY-NNNN`) from plain text, rendered DOM and network bodies, not only from anchors;
  - handles "show N entries" selects and lazy-loaded lists when rendering;
  - probes ids already referenced in `acquisition/sources.json` (e.g. 2016-0020) as a reachability check;
  - automatically falls back to id enumeration (`2014:<current year>`) when nothing else is found (`--no-enumerate` to disable);
  - uses a browser-like User-Agent and never raises on HTTP errors, so a 403 shows up in the report.
- Tests: 3 new (58 total in the supplied snapshot).


## 0.6.0 — 2026-12-01

- **VRP-REP pool with variant-based storage.** New naming convention puts the problem variant in every path and ID: `data/raw/vrp-rep/<VARIANT>/<vrprep-id>_<slug>/<instance>.xml`, instance id `VRPREP/<VARIANT>/<vrprep-id>/<stem>`, dataset id `VRPREP-<vrprep-id>`. Multi-variant datasets are stored once under their primary variant and found under every variant through the catalogue.
- `evrp_bench.vrprep`: variant normalisation and aliases, defensive reader for VRP-REP instance XML (namespaces, structural errors reported not raised), variant-aware catalogue and local index, inventory CSV.
- `evrp_bench.variants`: one index across **both** pools (EVRP registry corpus and VRP-REP). `list_variants()`, `list_by_variant("E-VRPTW" | "VRPTW" | ...)`. CLI: `evrp variants [--local]`, `evrp by-variant <VARIANT> [--pool evrp|vrprep]`, `evrp vrprep datasets|instances|inventory|validate|show|cite`.
- `scripts/vrprep_harvest.py` (`discover` / `plan` / `download`) and workflow `vrprep-acquisition.yml`: crawl VRP-REP (static HTML, Playwright rendering, or id enumeration), record variants, references and licences, download in batches, extract with the existing hardened ZIP/TAR helpers, validate XML, store by variant with a `SOURCE.json` provenance record, and open a PR. Licence gate: open licences (CC0, public domain, CC BY, CC BY-SA) are committed; CC BY-NC only with `--allow-noncommercial`; anything unclear stays in staging.
- Offline seed catalogue (`data/vrprep/seed_catalogue.json`, 65 datasets / variant labels from the VRP-REP translator overview) and variant glossary so listing by variant works before the first harvest. The seed has no download URLs and is not the live catalogue.
- The corpus lockfile now also pins VRP-REP files (`vrprep_instances`).
- Tests: 15 new tests including an end-to-end harvest against a local mock VRP-REP site (55 total in the supplied snapshot).


## 0.5.0 — 2026-12-01

- Added a unified access layer so every local instance can be discovered, loaded, validated, locked, cited and exported through one interface: Python API (`evrp_bench.list_instances / load / iter_instances`) and an `evrp` CLI (`list`, `show`, `datasets`, `validate`, `lock`, `verify`, `cite`, `export`, `pull`, `cards`).
- Added a canonical, source-preserving instance model (`model.py`): fields a source does not define stay `None`; source-specific fields are kept in `extras`.
- Added semantic validation (`semantic.py`): demand vs capacity, exact single-customer energy reachability through depot-connected charging nodes, time-window consistency and depot-return lower bounds. These are necessary conditions only, never a feasibility or optimality proof. Wired into the runner as `--semantic` and into the strict level of the custom validation workflow.
- Added dataset cards (`data/cards/EVRP-*.json`), generated from the registry and `acquisition/sources.json`; `evrp cards --check` fails on drift.
- Added a deterministic corpus lockfile (`data/evrp.lock.json`) with SHA-256 per instance; `evrp verify` detects missing or modified files.
- Added exporters: canonical JSON, and a clearly labelled CVRP *relaxation* in VRPLIB format; BibTeX generation for dataset record plus related papers.
- `evrp pull` plans an acquisition and refuses `manual_review` licence gates unless explicitly overridden; it does not download or commit anything itself.
- PR validation now also checks cards, semantic validation and the lockfile.
- Package imports are lazy (PEP 562), avoiding the runpy warning for `python -m evrp_bench.runner`.
- Tests: 22 new tests (40 total in the supplied snapshot).

## 0.4.0 — 2026-11-02

- Added a manually triggered, one-dataset-per-run acquisition workflow for EVRP-003 through EVRP-015.
- Added source-specific adapters for VRP-REP, DIMACS-derived variants, Mendeley Data, Zenodo, Dryad and GitHub.
- Added archive path-traversal/symlink checks, expansion/download limits, archive integrity checks, CSV/JSON/XLSX structural checks and SHA-256 inventories.
- Added a redistribution gate: only explicitly configured CC BY 4.0/CC0 sources can create a pull request; unclear/restricted sources remain runner artifacts and open licensing-review issues.
- Added automatic PR creation for successful licence-cleared acquisitions; failure and legal-review issues carry source, version, validation and run details.
- Added registry, acquisition-status CSV, manifest and README count updates after successful acquisition validation only.
- Separated raw acquisition/schema validation from semantic parser validation; the existing EVRP-001/002 parser corpus remains isolated until additional parsers are implemented.
- Preserved the latest supplied successful validation and smoke-test reports/logs.
- Local verification: 18 tests passed; all four workflow YAML files parsed; Python sources compile.

## 0.3.0 — 2026-11-02

- Expanded the dataset source catalogue to 15 source collections.
- Added a source-specific README and `dataset.json` card to every dataset folder.
- Explicitly separated catalogue records from locally integrated raw datasets.
- Added an acquisition-status matrix and SHA-256 manifest for local raw files.
- Added copy-ready APA 7, IEEE, BibTeX and Chicago repository citations.
- Added root contribution guidelines, issue forms and pull-request template.
- Added configurable manual GitHub Actions workflow with dataset, problem-family, instance-mode, exact-filename and validation-depth inputs.
- Added automated labelled issue creation for workflow failures.
- Added pull-request validation checks.
- Preserved the supplied GitHub Actions runner logs and original JSON/CSV/Markdown report export.
- Added local retest logs and regenerated full-corpus reports.
- Updated workflow actions to Node 24-compatible major versions to address the deprecation warning in the supplied runner export.
- Local verification: 13 tests passed; 109/109 local instances passed parser-level validation.

## 0.2.0

- Added source registry, problem taxonomy, citation/provenance documentation and expanded source catalogue.
- Added local parsers for Mavrovouniotis EVRP and Schneider/Goeke EVRPTW files.

## 0.1.0

- Initial uploaded benchmark snapshots and parser smoke tests.

## [0.3.1] - 2026-11-02

### Fixed
- Move checkout before creating `reports/` and `runner-logs/`; `actions/checkout` cleans the workspace and had removed the directories created earlier, causing `tee` to exit with `No such file or directory` in both validation workflows.
- Pass custom workflow selections to the failure-issue step using GitHub Actions expressions (`${{ inputs.* }}`) rather than literal JavaScript template fragments, so issue metadata records the actual inputs.

### Verified locally
- Python test suite: 13 passed.
- All three workflow YAML files parse successfully.
