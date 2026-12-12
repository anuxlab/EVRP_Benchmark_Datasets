# Workflows and local validation

Operational details for maintainers. The project overview is in the [README](../README.md).

All workflows are started by hand from the **Actions** tab (benchmark runs, data downloads, releases). The data workflows commit
their results **directly to the branch they were started on**; there are no automatic pull requests. A light set of checks runs on
pull requests from contributors.

| Workflow | Purpose |
|---|---|
| `vrprep-acquisition.yml` ("VRP-REP data") | download / discover / plan / organize the VRP-REP datasets (one folder each in `data/raw/`), refresh the index, commit |
| `public-datasets.yml` ("Public datasets") | fetch the sources in `acquisition/public_sources.json` (CVRPLIB, EURO-NeurIPS 2022, OR-Library, ...), refresh the index, commit |
| `dataset-acquisition.yml` | fetch one registered EVRP dataset, run the tests, commit when its licence allows |
| `dataset-smoke-tests.yml`, `custom-benchmark-validation.yml` | validate the files that are stored |
| `pr-validation.yml` | checks on pull requests |
| `release.yml` | publish to PyPI - owner only, needs approval ([RELEASING.md](RELEASING.md)) |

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


## Licensing

The software code is MIT-licensed. Each dataset retains its own licence and attribution requirements. Public availability does not imply redistribution rights; some datasets may only be linked with download instructions. Review the README and licence of every source folder before commercial or public redistribution.



## Reading a Public datasets run

| You want to know | Look at |
|---|---|
| Which sources worked, how long, how many files and MB | `public-sources-report.md` (also on the run page); one row per source, with the next step for every failure |
| What happened to one source, line by line | `runner-logs/public.log`: `grep '\[PUB-005\]' runner-logs/public.log` |
| Every HTTP request and file, with times and hashes | `runner-logs/public-events.jsonl`: `jq 'select(.source=="PUB-005" and .kind=="http")' runner-logs/public-events.jsonl` |
| Everything about a source as data | `public-sources-results.json` (settings, HTTP counts, file list with sha256, traceback, server diagnosis) |
| What a page or server really returned | `public-debug/PUB-005/` (`page.html`, `response-*.html`, `diagnosis.json`, `traceback.txt`) |
| The machine, versions, disk, inputs | the first lines of `public.log` and the "Run overview" step |
| What was committed and pushed | the "What the download changed" and "Commit and push" steps; the last line says whether the remote branch is at the pushed commit |

A source that is cut by its time limit says `timed out` and names the last failed request; a source the run had no time left for says `not attempted`.
