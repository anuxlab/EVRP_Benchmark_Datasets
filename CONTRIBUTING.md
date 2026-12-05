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
- Run the tests before every pull request. They are fast, and they check the dataset index, the file readers, the workflows and the packaging.
- Write code that also runs on Python 3.10 and 3.11 (the automation uses 3.11): for example, no backslashes inside f-string expressions.
- After changing datasets, run `evrp index --write` so `data/dataset_index.csv`, `data/dataset_index.json` and the numbers in the README stay current (the workflows do this automatically when they add data).

### Adding a dataset

1. Open a Discussion or an issue with the dataset name, source link, authors and paper (or fill the "Dataset source proposal" issue form).
2. A maintainer adds the dataset: the files go into `data/raw/` (VRP-REP files are named `VRPREP_<VARIANT>_<id>_<name>.<ext>`), a row appears in the index, and `data/raw/README.md` gets its line.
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
