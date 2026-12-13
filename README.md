<div align="center">

# EVRP Benchmark Datasets

**Open benchmark data for the Electric Vehicle Routing Problem - one index, one command, every problem variant.**

<!-- INDEX-BADGES:START -->
[![total datasets: 173](https://img.shields.io/badge/total_datasets-173-1f6feb)](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/data/dataset_index.csv)
[![index rows: 181](https://img.shields.io/badge/index_rows-181-0969da)](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/data/dataset_index.csv)
[![problem variants: 101](https://img.shields.io/badge/problem_variants-101-8250df)](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/data/dataset_index.csv)
[![stored in repo: 149](https://img.shields.io/badge/stored_in_repo-149-2da44e)](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/data/dataset_index.csv)
[![data files: 44643](https://img.shields.io/badge/data_files-44643-bf8700)](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/data/dataset_index.csv)
<!-- INDEX-BADGES:END -->
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab)
![Licence](https://img.shields.io/badge/code%20licence-MIT-2da44e)
[![Discussions](https://img.shields.io/badge/ask%20or%20suggest-Discussions-8250df)](https://github.com/anuxlab/EVRP_Benchmark_Datasets/discussions/24)

[Dataset index](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/data/dataset_index.csv) ·
[Wiki](https://github.com/anuxlab/EVRP_Benchmark_Datasets/wiki) ·
[Contributing](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/CONTRIBUTING.md) ·
[Data sources](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/docs/DATA_SOURCES.md) ·
[Changelog](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/CHANGELOG.md)

</div>

Electric fleets turn routing into a joint question of **paths, battery, charging and time**. Researchers have published many benchmark sets for it, spread over different websites, file formats and problem variants. This repository brings them together, gives every dataset one row in a single searchable table, and offers a small command-line tool and Python library to find and use the data by problem variant.

It is built for **researchers and students** who need instances to test algorithms, **industry teams** who want realistic test cases for fleet and charging planning, and **anyone** who wants to know what data exists for a given variant.

## Contents

[Quick start](#quick-start) · [The dataset index](#the-dataset-index) · [Find data by problem variant](#find-data-by-problem-variant) · [Where the data comes from](#where-the-data-comes-from) · [Repository layout](#repository-layout) · [Work done so far](#work-done-so-far) · [Where we are heading](#where-we-are-heading) · [Contributing](#contributing) · [For maintainers](#for-maintainers) · [Citing and licences](#citing-and-licences)

## Quick start

**Install** (Python 3.10 or newer, no other requirements):

```bash
pip install evrp-benchmark-datasets            # once released on PyPI
pip install git+https://github.com/anuxlab/EVRP_Benchmark_Datasets.git   # available now
```

**Get data and look around:**

```bash
evrp fetch EVRP-002          # download one dataset (Schneider-Goeke electric VRP with time windows)
evrp fetch --variant CVRP    # or everything stored for a problem variant
evrp variants --local        # the problem variants you now have, and how many instances
evrp list                    # list the instances
evrp show EVRP-002/c101C10   # details of one instance
```

**Use it from Python:**

```python
import evrp_bench as evrp

for inst in evrp.iter_instances(dataset="EVRP-002", customers=(10, 100), time_windows=True):
    print(inst.id, inst.n_customers, inst.n_stations, inst.vehicle.battery_capacity)
```

Working from a clone of this repository, the data is already there and `evrp fetch` is not needed. To work on the repository **without downloading all datasets**, see [sparse checkout](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/CONTRIBUTING.md#work-without-downloading-the-datasets-sparse-checkout).

## The dataset index

The heart of the project is one table that lists every dataset and says where its data, authors and source are:

> **[`data/dataset_index.csv`](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/data/dataset_index.csv)** - the table (open it on GitHub, in Excel or in Google Sheets)
> **[`data/dataset_index.json`](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/data/dataset_index.json)** - the same rows for programs, with the full list of files per dataset

One row per dataset and problem variant. A dataset that belongs to several variants appears once for each. The **total datasets** badge counts distinct datasets; the **index rows** badge counts the rows of this table, so it is larger when a dataset belongs to several variants.

| Column | What it tells you |
|---|---|
| `sl_no` | Serial number of the row |
| `variant_name` | The problem variant, for example `E-VRPTW` (electric VRP with time windows), `E-CVRP`, `CVRP`, `VRPTW` |
| `dataset_name` | The name of the dataset |
| `local_source` | **Clickable link to the dataset's folder in this repository** (for datasets stored as a single file, to that file). `NA` means the dataset is listed but its files are not stored here yet |
| `dataset_source` | The citation: who published it, when, where |
| `author_name` | The authors |
| `cited_source_link` | Clickable link to the cited paper or page (usually a DOI) |

When a value is unknown it says **`NA`**; nothing is left blank.

An excerpt (shortened):

| sl_no | variant_name | dataset_name | local_source | author_name | cited_source_link |
|---|---|---|---|---|---|
| 1 | E-CVRP | Mavrovouniotis E-CVRP benchmark | [data/raw/mavrovouniotis-upload](https://github.com/anuxlab/EVRP_Benchmark_Datasets/tree/main/data/raw/mavrovouniotis-upload) | Michalis Mavrovouniotis, Charalambos Menelaou, ... | https://doi.org/10.1109/CEC48606.2020.9185753 |
| 2 | E-VRPTW | Schneider-Goeke E-VRPTW instances | [data/raw/mendeley-evrptw/evrptw_instances](https://github.com/anuxlab/EVRP_Benchmark_Datasets/tree/main/data/raw/mendeley-evrptw/evrptw_instances) | Michael Schneider, Andreas Stenger, Dominik Goeke | https://doi.org/10.1287/trsc.2013.0490 |
| 3 | E-VRP-NL | Montoya et al. nonlinear charging benchmark | NA | Alejandro Montoya, Christelle Guéret, ... | https://doi.org/10.1016/j.trb.2017.02.004 |

### How to read it

- **On GitHub:** click `dataset_index.csv`. GitHub shows it as a table with search; click any link in it.
- **In Excel or Google Sheets:** download the file and open it (Google Sheets: *File → Import*). Use the filter on `variant_name` to see one problem variant.
- **In Python:**
  ```python
  import pandas as pd
  index = pd.read_csv("https://raw.githubusercontent.com/anuxlab/EVRP_Benchmark_Datasets/main/data/dataset_index.csv")
  index[index.variant_name == "E-VRPTW"][["dataset_name", "local_source", "cited_source_link"]]
  ```
- **From a program that needs the files:** use the JSON; every row has `files` (repository paths) and `file_count`.
- **From the command line:** `evrp index` prints the totals; `evrp by-variant E-VRPTW` lists the instances you have.

### Keeping it accurate

The index is refreshed by the workflows whenever data is added, and you can refresh it yourself with `evrp index --write`. The refresh **never overwrites a cell that a person has edited**; it only fills cells that say `NA`, and always updates the `local_source` link to match what is really in the repository. To let a cell be filled again, set it back to `NA`. Rows added by hand are kept. The badges at the top of this page are updated at the same time.

Spotted a wrong or missing author or link? Tell us in [Discussions](https://github.com/anuxlab/EVRP_Benchmark_Datasets/discussions/24); no technical skills needed (see [Contributing](#contributing)).

## Find data by problem variant

```bash
evrp variants --local                       # problem variants you have data for
evrp by-variant E-VRPTW                     # every instance of one variant
evrp by-variant VRPTW --pool vrprep         # only the VRP-REP datasets of that variant
evrp vrprep datasets --variant CVRP         # datasets listed for a variant
evrp vrprep instances --variant VRPTW --time-windows --valid-only
```

```python
evrp.list_variants(local_only=True)
for row in evrp.list_by_variant("VRPTW"):
    print(row["pool"], row["id"], row["size"])
```

## Where the data comes from

| Group | What | How it is added |
|---|---|---|
| **Electric routing datasets** | E-CVRP, E-VRPTW, nonlinear charging, capacitated charging stations, mixed fleets, two-echelon, vehicle-to-grid, gradient-aware, backhauls, low-emission zones, dial-a-ride, drone routing - 15 records with authors, DOI and licence in [`data/registry`](https://github.com/anuxlab/EVRP_Benchmark_Datasets/tree/main/data/registry) | workflow *Dataset acquisition* |
| **VRP-REP** | the public datasets of the [Vehicle Routing Problem Repository](https://www.vrp-rep.org/): classic variants (CVRP, VRPTW, MDVRP, PVRP and many more) that electric routing builds on. One folder per dataset: `VRPREP_<VARIANT>_<id>_<name>` | workflow *VRP-REP data* |
| **Other public sources** | CVRPLIB (with best-known solutions), the EURO Meets NeurIPS 2022 real-world instances, OR-Library p-median, MDPLIB dispersion instances | workflow *Public datasets* ([list and ideas for more](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/docs/DATA_SOURCES.md)) |

Only datasets that their publishers list as public are used, and **no file is skipped**: a file above 50 MB is stored gzip-compressed (`name.xml.gz`), and split into parts (`name.xml.gz.part001`, ...) if it would still be too large for GitHub, so every dataset is complete. `evrp` reads these files directly; to restore the original by hand use `gunzip name.xml.gz` (or `cat name.xml.gz.part* | gunzip > name.xml`).

## Repository layout

```text
data/
  dataset_index.csv          the main index (start here)
  dataset_index.json         the same, for programs
  raw/                       one folder per dataset
    README.md                short hand-written table: number, dataset, variant, source
    mendeley-evrptw/         an electric routing dataset
    VRPREP_VRPTW_2014-0012_solomon-100/    a VRP-REP dataset: variant and id in the folder name
    CVRPLIB_CVRP/            another public source
  registry/                  dataset records: authors, DOI, licence, problem variant
  vrprep/                    the VRP-REP catalogue and variant glossary
acquisition/                 where each dataset can be obtained (source settings)
src/evrp_bench/              the Python library and the `evrp` command
.github/workflows/           the automation (data download, release)
docs/                        guides: workflows, maintenance, releasing, data sources, design
```

## Work done so far

| Stage | What was delivered |
|---|---|
| **Foundations** | A record for each of 15 electric routing datasets with authors, DOI, problem variant and licence status; two datasets stored with 109 instances and checked file by file |
| **Automation** | Workflows to check the stored data, to fetch a dataset safely (archive checks, checksums, licence gate), and to run on demand from the Actions tab; results are committed directly to the repository |
| **Tools** | The `evrp` command and Python library: list, load and export instances, filter by size or time windows, battery and capacity sanity checks, BibTeX output, a checksum lock file |
| **VRP-REP** | The public VRP-REP catalogue was discovered (95 datasets with their variants) and downloaded through a real browser, one folder per dataset named by variant |
| **Knowledge base** | A 19-chapter wiki on the electric routing problem, its models, solvers, benchmarks, facility-location mathematics (p-dispersion, r-gathering), quick commerce and industry use (in the repository [wiki](https://github.com/anuxlab/EVRP_Benchmark_Datasets/wiki)) |
| **Index and packaging** | The main dataset index, `evrp fetch` for pip users, a PyPI release workflow that only the owner can run, and contribution routes for non-technical users, including sparse checkout for contributors |
| **More sources** | A *Public datasets* workflow that adds CVRPLIB, the EURO Meets NeurIPS 2022 instances, OR-Library and MDPLIB dispersion instances to the same index |

## Where we are heading

Short term:

- Store the 13 electric routing datasets that are still only listed (they need their licences confirmed), and keep adding sources.
- Fill every `NA` in the index: authors, papers and links for all VRP-REP datasets.
- First release on PyPI, with a DOI through Zenodo, so the package and data can be cited.

Next:

- **Best-known results** for each dataset, with who found them, so new methods can be compared fairly.
- A **solution checker** that confirms a route plan respects battery, load and time windows.
- **Ready-to-run recipes** for common solvers on every dataset.
- **Instance generators** with documented settings, for variants where no benchmark exists yet.

Longer term:

- Real-world data from industry (depots, chargers, demand patterns) in anonymised form, and case studies of how fleets use the benchmarks.
- Benchmarks for learning-based and AI-assisted routing methods.
- Notebooks, tutorials and teaching material, and a documentation site.

Have an idea that would make research or industry work easier? Post it in [Discussions](https://github.com/anuxlab/EVRP_Benchmark_Datasets/discussions/24).

## Contributing

**You do not need to be technical.** Open the [Discussions thread](https://github.com/anuxlab/EVRP_Benchmark_Datasets/discussions/24) or [raise an issue](https://github.com/anuxlab/EVRP_Benchmark_Datasets/issues/new/choose) and describe what you saw or need in plain words - a dataset that is missing, a wrong author or link, a file that will not open, or a feature that would help your work. The author and the team members make the changes; you do not have to edit anything.

If you work with code or data, the [contribution guide](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/CONTRIBUTING.md) explains the setup, how to add a dataset, how to edit the index, and how to use **sparse checkout** to work on the repository without downloading every dataset.

## For maintainers

- Workflows and local checks: [docs/WORKFLOWS.md](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/docs/WORKFLOWS.md)
- Dataset folders, moving earlier files, cleaning history: [docs/MAINTENANCE.md](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/docs/MAINTENANCE.md)
- Publishing to PyPI (owner-only, needs approval): [docs/RELEASING.md](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/docs/RELEASING.md)
- Other public sources, and ideas for more: [docs/DATA_SOURCES.md](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/docs/DATA_SOURCES.md)
- Design of the access layer: [docs/FRAMEWORK.md](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/docs/FRAMEWORK.md)

## Citing and licences

The code of this project is released under the [MIT licence](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/LICENSE). **The datasets keep the terms of their original authors.** If you use a dataset, please cite the paper listed for it in the index (`dataset_source` and `cited_source_link`) and, for VRP-REP data, the VRP-REP repository. To cite this repository itself, use the "Cite this repository" button on GitHub ([CITATION.cff](https://github.com/anuxlab/EVRP_Benchmark_Datasets/blob/main/CITATION.cff)).
