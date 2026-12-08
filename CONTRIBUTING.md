# Contributing

Thank you for helping. You do **not** need to know Git or Python to contribute: if you can describe what you found or what you need, that is enough. The author and the other team members take care of everything technical.

## Pick the route that suits you

| You want to… | Where | Skills needed |
|---|---|---|
| Suggest a dataset, a paper or a variant we are missing | [Discussions](https://github.com/anuxlab/EVRP_Benchmark_Datasets/discussions/24) | none |
| Ask a question or share how you use the data | [Discussions](https://github.com/anuxlab/EVRP_Benchmark_Datasets/discussions/24) | none |
| Report a wrong or missing author, citation, link or variant name | [New issue](https://github.com/anuxlab/EVRP_Benchmark_Datasets/issues/new/choose) | none |
| Report a bug or a broken download | [New issue](https://github.com/anuxlab/EVRP_Benchmark_Datasets/issues/new/choose) | none |
| Propose a feature for researchers or industry users | [Discussions](https://github.com/anuxlab/EVRP_Benchmark_Datasets/discussions/24) or an issue | none |
| Fix data entries, write code, add tests or docs | Pull request (below) | Git, Python |

### If you are not a programmer

1. Open the [Discussions thread](https://github.com/anuxlab/EVRP_Benchmark_Datasets/discussions/24) (or an issue) and write in plain words: what you saw, which dataset, and a link if you have one.
2. That is all. A maintainer reads it, decides what to change, edits the files and replies. You never have to touch the repository, the workflows or the index file.

Helpful details when you have them (all optional): the dataset name, the problem variant, who the authors are, the paper or DOI, where the files can be downloaded, and whether the licence allows redistribution.

### If you can work with files

You can correct `data/dataset_index.csv` directly (it is a plain table; see the README) and open a pull request. Cells you edit are never overwritten by the automation; cells that say `NA` are filled in automatically when the information becomes available, so leave `NA` where you do not know.

## For developers

```bash
git clone https://github.com/anuxlab/EVRP_Benchmark_Datasets.git
cd EVRP_Benchmark_Datasets
python -m venv .venv && source .venv/bin/activate
pip install -e ".[test]"
python -m pytest -q
```

- Python 3.10 or newer; the package has no runtime dependencies (keep it that way unless there is a strong reason).
- Run the tests before every pull request. They check the dataset index, the file readers, the workflows and the packaging.
- Write code that also runs on Python 3.10 and 3.11 (the automation uses 3.11): for example, no backslashes inside f-string expressions.
- After changing datasets, run `evrp index --write` so `data/dataset_index.csv`, `data/dataset_index.json` and the badges in the README stay current (the workflows do this automatically when they add data).

### Work without downloading the datasets (sparse checkout)

`data/raw/` holds every dataset and keeps growing, so you usually do not want a full copy of it just to edit code, documentation or the index. Git can download only what you need. These commands were tested with Git 2.43; use Git 2.37 or newer.

**Option A - everything except the dataset folders** (code, docs, workflows, the index, and `data/raw/README.md`):

```bash
git clone --filter=blob:none --no-checkout https://github.com/anuxlab/EVRP_Benchmark_Datasets.git
cd EVRP_Benchmark_Datasets
git sparse-checkout init --no-cone
git sparse-checkout set '/*' '!/data/raw/*/'
git checkout main
```

**Option B - only the parts you name** (smallest download):

```bash
git clone --filter=blob:none --sparse https://github.com/anuxlab/EVRP_Benchmark_Datasets.git
cd EVRP_Benchmark_Datasets
git sparse-checkout set src tests docs .github data/registry data/vrprep
```

Files that sit directly in a chosen folder's parents (the root files, and `data/dataset_index.csv`) are included automatically in this mode.

**Add one dataset folder when you need it, and remove it again:**

```bash
git sparse-checkout add data/raw/VRPREP_CVRP_2014-0001_augerat-set-a     # download just this dataset
git sparse-checkout set '/*' '!/data/raw/*/'                              # back to Option A (frees the disk space)
git sparse-checkout disable                                               # get everything (a full copy)
```

**Commit and push as usual** - only the files you changed are involved, and nothing is downloaded for the folders you left out:

```bash
git switch -c fix-author-names
# edit data/dataset_index.csv or data/raw/README.md ...
git add data/dataset_index.csv data/raw/README.md
git commit -m "index: fill in authors for the Augerat sets"
git push origin fix-author-names          # maintainers: push to a branch; everyone else: push to your fork (below)
```

**If you do not have write access**, fork first (the *Fork* button on GitHub, or `gh repo fork --clone=false anuxlab/EVRP_Benchmark_Datasets`), then use your fork's address in the `git clone` line above and open a pull request from your branch.

**Smallest of all - no Git at all:** open a file such as `data/dataset_index.csv` on GitHub, click the pencil icon, edit and choose *Propose changes*.

### Adding a dataset

1. Open a Discussion or an issue with the dataset name, source link, authors and paper (or fill the "Dataset source proposal" issue form).
2. A maintainer adds the dataset: its files go into their own folder under `data/raw/` (VRP-REP datasets: `VRPREP_<VARIANT>_<id>_<slug>/`), a row appears in the index, and `data/raw/README.md` gets its line. Public sources can also be added to `acquisition/public_sources.json` so the **Public datasets** workflow fetches them.
3. If the format is new, a reader is added to `src/evrp_bench/` with tests that use two or three real files.

### Pull requests

Keep them small and focused, describe what changed and why, and mention the issue or discussion. The automated workflows commit data directly to the main branch; pull requests are for human changes to code, documentation and the index.

## Ideas that would make the project more useful

If you want to help shape where this goes, these are the directions we think matter most for academic and industrial users:

- **More datasets and variants**: nonlinear charging, capacitated stations, two-echelon, vehicle-to-grid, mixed fleets, dial-a-ride, drones - and the authors, papers and links for each.
- **Reference solutions**: best-known results with who found them, so new methods can be compared fairly.
- **Solution checkers**: a small program that confirms a route plan really respects battery, load and time windows.
- **Solver connectors**: ready-to-run recipes for common solvers (OR-Tools, PyVRP, HGS and others) on every dataset.
- **Instance generators**: documented ways to create new instances from real data, with the settings recorded.
- **Real-world data**: anonymised depot, charging-station and demand data from industry, and case studies of how fleets use the benchmarks.
- **Tutorials and translations**: notebooks, short guides, and documentation in other languages.
- **Teaching material**: exercises built on the datasets.

Not sure where your idea fits? Post it in [Discussions](https://github.com/anuxlab/EVRP_Benchmark_Datasets/discussions/24).

## Be kind

Be respectful and assume good intentions. Questions are welcome at any level, and nobody is expected to know the whole field.
