# EVRP Benchmark Datasets

[![Catalogued collections](https://img.shields.io/badge/catalogued%20collections-15-2563eb)](DATASET_CATALOG.md)
[![Locally integrated](https://img.shields.io/badge/locally%20integrated-2-16a34a)](data/registry/evrp_dataset_registry.json)
[![Locally validated instances](https://img.shields.io/badge/instances%20validated-109-16a34a)](reports/dataset_summary.csv)
[![Validation](https://img.shields.io/badge/CI-manual%20%2B%20PR-0f766e)](.github/workflows/)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776ab)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/code%20license-MIT-yellow.svg)](LICENSE)

**A provenance-first, research-oriented collection of Electric Vehicle Routing Problem (EVRP) benchmark sources, instance files, dataset documentation, and reproducible validation workflows.**

The goal is to help researchers and practitioners evaluate algorithms across diverse routing formulations—not to present unrelated problem variants as if they were interchangeable.

> **Corpus status (2 November 2026):** 15 curated source collections are catalogued (12 freight EVRP/VRP variants and 3 adjacent electric-mobility families). Two collections currently have raw files locally integrated: 17 Mavrovouniotis-uploaded `.evrp` instances and 92 Schneider/Goeke EVRPTW `.txt` instances, for **109 parser-validated local instances**. The other 13 source folders contain source-specific READMEs and acquisition instructions, but are not falsely counted as locally downloaded data.

## At a glance

| Metric | Current count | Meaning |
|---|---:|---|
| Curated source collections | **15** | Research/official source records with citations and problem-family metadata |
| Locally integrated datasets | **2** | Actual raw files present in this repository snapshot |
| Parser-validated instances | **109** | 17 `.evrp` + 92 EVRPTW `.txt` files |
| Parser-level passes in supplied runner | **109 / 109** | Structural parsing only; not mathematical feasibility or optimality |
| Additional source folders | **13** | README, metadata and acquisition/licence instructions; files not yet ingested |

Counts are generated from the current registry and validation snapshot. They will change only after a source release has been acquired, licence-reviewed, checksummed, parsed and validated.

## Benchmark diversity

The catalogue covers:

- Classical EVRP / E-CVRP and load-dependent energy
- EVRPTW and mixed electric/conventional fleets
- Nonlinear charging and capacitated charging stations
- Multiple charging technologies and partial recharging
- Two-echelon EVRP
- Dynamic electricity prices and vehicle-to-grid (V2G)
- Road-gradient and load-dependent energy
- Backhauls and uncertain travel/service conditions
- Low-emission-zone routing
- Adjacent electric dial-a-ride, EV-drone routing and electric shuttle DARP

See [Dataset catalogue](DATASET_CATALOG.md) and [Problem taxonomy](docs/PROBLEM_TAXONOMY.md).

## Repository layout

```text
.
├── .github/
│   ├── ISSUE_TEMPLATE/
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/
│       ├── dataset-smoke-tests.yml
│       ├── custom-benchmark-validation.yml
│       ├── dataset-acquisition.yml
│       └── pr-validation.yml
├── acquisition/
│   ├── sources.json                 # 13 source-specific adapters and licence gates
│   └── README.md
├── scripts/acquire_dataset.py       # source download, integrity checks and staging
├── data/
│   ├── raw/                         # source folders; only validated acquisitions are committed
│   ├── registry/evrp_dataset_registry.json
│   ├── acquisition_status.csv
│   └── manifest.json
├── docs/
│   ├── CITATION_AND_PROVENANCE.md
│   ├── CONTRIBUTING.md
│   ├── DATA_DICTIONARY.md
│   ├── PROBLEM_TAXONOMY.md
│   └── RUNNER_LOGS_AND_ARTIFACTS.md
├── artifacts/
│   ├── runner_logs/                 # supplied full runner log export
│   └── runner_reports/              # supplied JSON/CSV/Markdown report snapshot
├── reports/                         # current local validation reports
├── src/evrp_bench/                  # parsers, registry, compatibility and runner
└── tests/
```

## Start here

1. Read the dataset-specific `README.md` inside the corresponding `data/raw/<dataset-folder>/`.
2. Check [DATASET_CATALOG.md](DATASET_CATALOG.md) for source links, DOI, publication, use cases and eligibility.
3. Check [data/registry/evrp_dataset_registry.json](data/registry/evrp_dataset_registry.json) for machine-readable metadata.
4. Review [data/acquisition_status.csv](data/acquisition_status.csv) before assuming a dataset is locally available.
5. Read [citation and provenance rules](docs/CITATION_AND_PROVENANCE.md) before publishing results.

## Use the collection (Python API and CLI)

```bash
pip install -e .            # no runtime dependencies
evrp datasets               # 15 dataset cards: licence gate, local count, DOI
evrp list --dataset EVRP-002 --customers 10:100 --time-windows
evrp show EVRP-002/c101C10 --semantic
evrp validate --semantic    # structural + semantic checks on the whole local corpus
evrp lock -o evrp.lock.json && evrp verify evrp.lock.json   # pin the exact corpus for a paper
evrp cite EVRP-002/c101C10  # BibTeX for the dataset record and its paper
evrp export EVRP-001/E-n22-k4 --format vrplib -o E-n22-k4.vrp  # CVRP relaxation, labelled as such
evrp pull EVRP-004          # plan an acquisition; refuses manual_review licence gates
```

```python
import evrp_bench as evrp
for inst in evrp.iter_instances(dataset="EVRP-002", customers=(10, 100), time_windows=True):
    assert evrp.check_instance(inst)["status"] == "passed"   # necessary conditions only
    print(inst.id, inst.n_customers, inst.vehicle.battery_capacity, inst.provenance["dataset_doi"])
```

See [docs/FRAMEWORK.md](docs/FRAMEWORK.md) for the design, the semantic checks and how to add a dataset.

### Problem variants and the VRP-REP pool

```python
import evrp_bench as evrp
evrp.list_variants(local_only=True)
for row in evrp.list_by_variant("VRPTW"):      # any pool
    print(row["pool"], row["id"], row["size"])
```

VRP-REP files are stored **flat in `data/raw/`**, with the variant and VRP-REP id in the file name (see the tracker below).

## Tracker - what is in this repository

Everything that exists is listed here. (`data/raw/README.md` is the hand-filled table of datasets; this section tracks the system.)

| Part | What | Where |
|---|---|---|
| EVRP corpus | 15 catalogued collections; 2 stored and parser-validated (109 instances) | `data/raw/mavrovouniotis-upload/`, `data/raw/mendeley-evrptw/`, `data/registry/` |
| VRP-REP pool | all public VRP-REP datasets, stored **flat** in `data/raw/` | files named `VRPREP_<VARIANT>_<vrprep-id>_<name>.<ext>` |
| VRP-REP catalogue | live list of datasets, variants and download links (written by the `discover` step) | `data/vrprep/catalogue.json` |
| Dataset table (manual) | serial number, dataset name, variant, source | `data/raw/README.md` |
| Python API / CLI | list and load by dataset, parameter or problem variant | `src/evrp_bench/`, command `evrp` |
| Workflows | `vrprep-acquisition.yml` (VRP-REP: download / discover / plan / flatten), `dataset-acquisition.yml` (EVRP collections), smoke / custom validation, PR checks | `.github/workflows/` |
| Wiki | knowledge base for the domain | `EVRP_Wiki.zip` (published to the GitHub wiki) |

**Rules for the VRP-REP pool**

- Only datasets VRP-REP lists as *public* are fetched; private ones never. Files larger than the size limit (default 10 MB) are skipped, nothing else is dropped.
- No sub-folders, no per-dataset metadata files. The file name identifies the variant (first variant when a dataset has several), the VRP-REP id and the original file name; sub-folders inside an archive are folded into the name with `-`.
- Actions **commit directly** to the branch (in chunks of at most 1,500 files per push); there are no pull requests.
- A dataset already present in `data/raw/` (any file with its id in the name) is not fetched again.

**Workflow `VRP-REP data` (Actions tab → Run workflow)**

| mode | does |
|---|---|
| `download` | discovers the catalogue if needed, fetches public datasets (browser downloads), stores them flat in `data/raw/`, commits. The run summary prints rows ready to paste into `data/raw/README.md` and lists skipped large files. |
| `discover` | refreshes `data/vrprep/catalogue.json` only |
| `plan` | lists what `download` would fetch |
| `flatten` | one-off: moves the earlier nested layout (`data/raw/vrp-rep/<VARIANT>/<id>_<slug>/...`) into flat files and deletes its extra metadata files |

```bash
evrp variants --local                 # variant codes with local data, per pool
evrp by-variant VRPTW                 # local instances of a variant (EVRP corpus + VRP-REP)
evrp vrprep datasets --variant CVRP   # catalogued VRP-REP datasets of a variant
evrp vrprep instances --variant VRPTW --time-windows --valid-only
```

## Local installation and validation

```bash
git clone https://github.com/anuxlab/evrp_benchmark_datasets.git
cd evrp_benchmark_datasets

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -e ".[test]"

# Unit tests and registry checks
PYTHONPATH=src pytest -vv

# All currently local instances
PYTHONPATH=src python -m evrp_bench.runner \
  --data data/raw --out reports \
  --dataset all --problem-variant all --instance-mode all

# One source collection
PYTHONPATH=src python -m evrp_bench.runner \
  --data data/raw --out reports --dataset EVRP-001

# Representative samples from all locally integrated collections
PYTHONPATH=src python -m evrp_bench.runner \
  --data data/raw --out reports --dataset all --instance-mode representative

# Exact instance selection
PYTHONPATH=src python -m evrp_bench.runner \
  --data data/raw --out reports --dataset EVRP-001 \
  --instance-mode custom --instance-names "E-n22-k4.evrp"
```

## GitHub Actions

All workflows retain manual execution for benchmark runs. The repository additionally runs lightweight pull-request checks.

### 1. Smoke test

`.github/workflows/dataset-smoke-tests.yml`

- Run all local files or representative examples.
- Check parser and registry integrity.
- Upload JSON, CSV, Markdown reports and runner logs.

### 2. Custom benchmark validation

`.github/workflows/custom-benchmark-validation.yml`

Open **Actions → Custom EVRP benchmark validation → Run workflow**. The form provides:

| Input | Choices / purpose |
|---|---|
| Dataset | `all` or a registered dataset ID (`EVRP-001` … `EVRP-015`) |
| Problem variant | `all`, EVRP, E-CVRP, EVRPTW, nonlinear charging, capacitated stations, mixed fleet, 2E-EVRP, V2G, gradient, DARP, EV-drone |
| Instance mode | `all`, `representative`, `custom` |
| Instance names | Exact comma-separated filenames for custom mode |
| Max instances | `0` for unlimited, otherwise a positive cap |
| Validation level | `quick`, `standard`, `strict` |
| Fail on empty | Fail if no matching local instance exists |

**GitHub limitation:** `workflow_dispatch` choice options are static YAML values; GitHub does not populate dropdown choices dynamically from the registry. The exact per-dataset instance list is therefore provided by `custom` filename input, with all/representative shortcuts.

A selected dataset with no local files is reported as *catalogued but not ingested*. It is not silently downloaded or counted as tested.

### 3. Dataset acquisition

`.github/workflows/dataset-acquisition.yml`

Open **Actions → Dataset acquisition → Run workflow** and select one missing collection (`EVRP-003` … `EVRP-015`) per run. The runner uses a source-specific adapter (VRP-REP, Mendeley, Zenodo, Dryad, GitHub, or the DIMACS derived-set specification), downloads to an ephemeral staging directory, checks archive safety and file integrity, and records SHA-256 checksums.

- Licence-cleared sources are copied into their `data/raw/` folder and **committed directly to the branch the workflow was started on** (no pull request). The repository test suite runs first; a failing suite blocks the commit.
- Sources with unclear or restrictive redistribution terms are not committed. The runner uploads the report and opens a `licensing-review` issue.
- Download or validation failures open a detailed `acquisition-failure` issue with source, run, error and artifact references.
- README integrated-collection counts are updated only after a licence-cleared acquisition passes structural validation. Parser-validated instance counts remain unchanged until a dataset-specific parser passes.

See [acquisition adapters and source-by-source licence policy](acquisition/README.md) and [the acquisition policy](docs/DATASET_ACQUISITION.md).

### 4. Pull-request checks

`pr-validation.yml` runs tests, registry checks and corpus inventory validation for proposed changes. It does not run optimization solvers.

### Failure triage

When a manual validation workflow fails, it creates a GitHub Issue with labels `datasets`, `ci-failure`, and `workflow-failure`. Runner output and inspection reports are uploaded even on failure. See [runner logs and artifacts](docs/RUNNER_LOGS_AND_ARTIFACTS.md).

## Compatibility and scientific validity

`direct_fit`, `conditional_fit`, `candidate_direct`, `unsupported` and `not_applicable` are dataset-capability assessments. A parser pass means only that the implemented parser could read the expected structural fields. It is **not** proof of route feasibility, solver feasibility, optimality, or reproducibility of a published result.

Do not add time windows, prices, charging curves, fleet heterogeneity, road gradients or other missing fields without labelling the result as a derived instance and recording every assumption.

## Citation

If you use this repository, please cite the collection **and** the original dataset release and primary paper for each benchmark family used. Copy-ready APA, IEEE, BibTeX and Chicago styles are in [docs/CITATION_AND_PROVENANCE.md](docs/CITATION_AND_PROVENANCE.md). The repository also provides [CITATION.cff](CITATION.cff).

## Licensing

The software code is MIT-licensed. Each dataset retains its own licence and attribution requirements. Public availability does not imply redistribution rights; some datasets may only be linked with download instructions. Review the README and licence of every source folder before commercial or public redistribution.

## Contributing

New datasets, format adapters, parameter dictionaries and validation tests are welcome. Follow [CONTRIBUTING.md](docs/CONTRIBUTING.md), open a dataset issue first for a new source, and submit a PR with provenance, licence review, tests and a validation report.

## Scope and roadmap

Current release: catalogue + two parser-validated snapshots + source-specific acquisition workflow + configurable CI. Next work: run the acquisition workflow once per missing source, review each PR/licence issue, add dedicated semantic parsers for each accepted format, implement a canonical typed schema and mathematical consistency checks, then introduce solver adapters and reproducible algorithm benchmarking.
