# Public data sources

What the project stores today, what the **Public datasets** workflow can fetch, and what else is publicly available. Check the terms
of use of every source before redistributing its files.

## Already in the repository

| Source | What | How |
|---|---|---|
| Electric routing datasets (registry, 15 records) | E-CVRP, E-VRPTW, nonlinear charging, capacitated stations, two-echelon, vehicle-to-grid ... | folders in `data/raw/`; two stored, the rest listed |
| [VRP-REP](https://www.vrp-rep.org/) | public datasets of classic routing variants (CVRP, VRPTW, MDVRP, PVRP and many more) | workflow **VRP-REP data** |

## Fetched by the Public datasets workflow (`acquisition/public_sources.json`)

| Id | Source | Variant | Access | Checked |
|---|---|---|---|---|
| PUB-001 | [CVRPLIB](https://galgos.inf.puc-rio.br/cvrplib/en/cvrp) - CVRP sets with best-known solutions (15 sets, 376 instances) | CVRP | `vrplib` package | yes |
| PUB-002 | [CVRPLIB](https://galgos.inf.puc-rio.br/cvrplib/en/vrptw) - VRPTW sets (3 sets, 456 instances) | VRPTW | `vrplib` package | yes |
| PUB-003 | [EURO Meets NeurIPS 2022](https://github.com/ortec/euro-neurips-vrp-2022-quickstart) - real-world VRPTW instances from ORTEC | VRPTW | Git, folder `instances` | yes |
| PUB-004 | [OR-Library](https://people.brunel.ac.uk/~mastjjb/jeb/orlib/pmedinfo.html) - p-median problems pmed1-40 (J. E. Beasley) | p-median | numbered files | page checked, file URLs confirmed on first run |
| PUB-005 | [MDPLIB 2.0](https://www.uv.es/rmarti/paper/mdp.html) - max-min diversity / dispersion instances (R. Marti et al.) | p-dispersion | link on the page | page checked, link confirmed on first run |

Run **Actions → Public datasets → Run workflow** with `sources = all` (every checked source) or a list such as `PUB-003,PUB-004`.
Each source is stored in its own folder, gets rows in `data/dataset_index.csv`, and no file is skipped: files above `--max-file-mb` (default 50) are stored gzip-compressed and, above `--part-mb` (default 90), split into parts, so every dataset stays complete.
To add a source, add an entry to `acquisition/public_sources.json` with one of the adapters `vrplib`, `git`, `files`, `zip` or `page_links`.

## Worth adding next (not automated yet)

| Source | Why it matters | Notes |
|---|---|---|
| [CVRPLIB XML100 and XL sets](https://galgos.inf.puc-rio.br/cvrplib/en/xml100) | very large CVRP sets (10,000 instances in XML100) | big: needs a size plan; use `--max-file-mb` and a subset |
| [Amazon Last Mile Routing Research Challenge data](https://aws.amazon.com/marketplace/pp/prodview-qnfsx6ndyocck) | real delivery routes (9,184 routes, five US metros) for testing models on real tours | AWS Open Data, CC BY-NC 4.0 (non-commercial); large |
| [OpM_LIB](https://grafo.etsii.urjc.es/optsicom/opm.html) | obnoxious p-median instances, derived from OR-Library | related to dispersion models |
| SINTEF TOP (Solomon, Gehring-Homberger, Li-Lim PDPTW) | the standard time-window and pickup-and-delivery sets | partly available through VRP-REP and CVRPLIB already |
| TSPLIB95 | the classic TSP / CVRP file format and instances | not checked in this session |
| ACN-Data (Caltech) and NREL Alternative Fuels Data Center | real electric-vehicle charging sessions and charging-station locations, useful to build realistic instances | not checked in this session; need free registration or an API key |
| OpenStreetMap, Open Charge Map | road networks and charger locations for generating real-world instances | not checked in this session; check licences (ODbL) |

Have a source we missed? Suggest it in [Discussions](https://github.com/anuxlab/EVRP_Benchmark_Datasets/discussions/24).


## Added in 0.11.0 (not yet run live)

| id | source | how | notes |
|---|---|---|---|
| PUB-001 | CVRPLIB (CVRP sets with best-known solutions) | `cvrplib_site` | replaces the vrplib package, whose 1.3.0 release still uses the old host (HTTP 404). The new URL scheme (`.../cvrplib/index.php/en/download/instance/<id>`, `.../bks/<id>`) was reported by a third party and must be confirmed by the first run |
| PUB-006 to PUB-011 | Li & Lim PDPTW, 100 / 200 / 400 / 600 / 800 / 1000 tasks (SINTEF TOP) | `page_links` | link texts ("pdp 100-cases" ...) seen on the SINTEF page; the zip links have not been fetched yet |
| PUB-012 | 2021 Amazon Last Mile Routing Research Challenge (9,184 real routes) | `manual` | public S3 bucket `amazon-last-mile-challenges`, licence CC BY-NC 4.0, large: listed in the index only |

Run them by name in the **Public datasets** workflow, for example `PUB-001,PUB-006,PUB-007`. Other sources worth adding once their download links are checked: the Gehring-Homberger VRPTW sets (SINTEF TOP), the Homberger / Cordeau / Breedam / Russell sets on the University of Malaga VRP page (neo.lcc.uma.es/vrp), DIMACS 2021 VRP challenge instances, TSPLIB, further OR-Library problem types.
