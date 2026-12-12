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


## Public sources (0.11.3)

All sources live in `acquisition/public_sources.json`, each with authors, citation and link (the index columns are filled from it). Run them in the **Public datasets** workflow: `all` = verified sources only, `try` = every source that can be downloaded automatically (failures are reported per source and do not stop the others), or a list such as `PUB-001,PUB-013`. "Listed only" entries get an index row with `NA` as local source; their download needs a login, an account or a decision by a person, and their citation text is written from memory and must be confirmed. Files above 50 MB are stored gzip-compressed (split above 90 MB), nothing is skipped.

| id | source | variant | how | status |
|---|---|---|---|---|
| PUB-001 | [CVRPLIB - capacitated VRP instance sets with best-known solutions](https://galgos.inf.puc-rio.br/cvrplib/en/cvrp) | CVRP | CVRPLIB site by id | not yet run live |
| PUB-002 | [CVRPLIB - VRP with time windows instance sets](https://galgos.inf.puc-rio.br/cvrplib/en/vrptw) | VRPTW | vrplib package | not yet run live |
| PUB-003 | [EURO Meets NeurIPS 2022 Vehicle Routing Competition - real-world VRPTW instances (ORTEC)](https://github.com/ortec/euro-neurips-vrp-2022-quickstart) | VRPTW | Git repository | run live, stored |
| PUB-004 | [OR-Library - uncapacitated p-median problems (pmed1-pmed40)](https://people.brunel.ac.uk/~mastjjb/jeb/orlib/pmedinfo.html) | p-median | numbered files | not yet run live |
| PUB-005 | [MDPLIB 2.0 - maximum diversity and dispersion (max-min) benchmark instances](https://www.uv.es/rmarti/paper/mdp.html) | p-dispersion | named link | not yet run live |
| PUB-006 | [Li & Lim PDPTW benchmark - 100-task instances (56 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | not yet run live |
| PUB-007 | [Li & Lim PDPTW benchmark - 200-task instances (60 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | not yet run live |
| PUB-008 | [Li & Lim PDPTW benchmark - 400-task instances (60 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | not yet run live |
| PUB-009 | [Li & Lim PDPTW benchmark - 600-task instances (60 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | not yet run live |
| PUB-010 | [Li & Lim PDPTW benchmark - 800-task instances (60 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | not yet run live |
| PUB-011 | [Li & Lim PDPTW benchmark - 1000-task instances (58 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | not yet run live |
| PUB-012 | [2021 Amazon Last Mile Routing Research Challenge dataset (9,184 real routes, five US metropolitan areas)](https://registry.opendata.aws/amazon-last-mile-challenges) | Last-mile routing | public S3 bucket | not yet run live |
| PUB-013 | [Gehring & Homberger VRPTW benchmark - 200 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/200-customers) | VRPTW | links on a page | not yet run live |
| PUB-014 | [Gehring & Homberger VRPTW benchmark - 400 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/400-customers) | VRPTW | links on a page | not yet run live |
| PUB-015 | [Gehring & Homberger VRPTW benchmark - 600 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/600-customers) | VRPTW | links on a page | not yet run live |
| PUB-016 | [Gehring & Homberger VRPTW benchmark - 800 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/800-customers) | VRPTW | links on a page | not yet run live |
| PUB-017 | [Gehring & Homberger VRPTW benchmark - 1000 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/1000-customers) | VRPTW | links on a page | not yet run live |
| PUB-018 | [TSPLIB95 - symmetric TSP instances](http://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/tsp/) | TSPLIB-TSP | links on a page | not yet run live |
| PUB-019 | [TSPLIB95 - asymmetric TSP instances](http://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/atsp/) | TSPLIB-ATSP | links on a page | not yet run live |
| PUB-020 | [TSPLIB95 - sequential ordering instances](http://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/sop/) | TSPLIB-SOP | links on a page | not yet run live |
| PUB-021 | [TSPLIB95 - capacitated VRP instances](http://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/vrp/) | CVRP | links on a page | not yet run live |
| PUB-022 | [OR-Library - capacitated VRP, Christofides, Mingozzi and Toth instances (vrpnc1-14)](https://people.brunel.ac.uk/~mastjjb/jeb/orlib/vrpinfo.html) | CVRP | numbered files | not yet run live |
| PUB-023 | [OR-Library - capacitated warehouse location problems (cap41-cap134 and larger)](https://people.brunel.ac.uk/~mastjjb/jeb/orlib/capinfo.html) | Capacitated facility location | links on a page | not yet run live |
| PUB-024 | [12th DIMACS Implementation Challenge - CVRP instances (incl. the new DIMACS 2021 sets), mirror of the challenge controller](https://github.com/laser-ufpb/CVRPController) | CVRP | Git repository | not yet run live |
| PUB-025 | [Felipe et al. green VRP with multiple recharging technologies and partial recharges - instance sets (100, 200, 400 customers)](http://www.mat.ucm.es/~gregoriotd/GVRPen.htm) | E-VRP-MTPR | links on a page | not yet run live |
| PUB-026 | [Green VRP (G-VRP) instances, Erdogan and Miller-Hooks, as distributed on the UNICAMP G-VRP page](https://ic.unicamp.br/~fusberti/problems/gvrp) | G-VRP | links on a page | not yet run live |
| PUB-027 | [Cordeau and Laporte dial-a-ride (DARP) benchmark instances](http://neumann.hec.ca/chairedistributique/data/darp/) | DARP | listed only (by hand) | by hand |
| PUB-028 | [Prodhon location-routing problem (LRP) instances](http://prodhonc.free.fr/Instances/instances_us.htm) | LRP | listed only (by hand) | by hand |
| PUB-029 | [Archetti et al. inventory routing problem (IRP) instances](http://or-brescia.unibs.it/instances) | IRP | listed only (by hand) | by hand |
| PUB-030 | [CARPLIB - capacitated arc routing benchmark sets (Belenguer and Benavent and others)](https://www.uv.es/belengue/carp.html) | CARP | listed only (by hand) | by hand |
| PUB-031 | [CVRPLIB XML100 - 10,000 CVRP instances with optimal solutions](https://galgos.inf.puc-rio.br/cvrplib/en/xml100) | CVRP | listed only (by hand) | by hand |
| PUB-032 | [CVRPLIB XL - large-scale CVRP instances (up to 10,000 customers)](https://galgos.inf.puc-rio.br/cvrplib/uploads/files/report.pdf) | CVRP | listed only (by hand) | by hand |
| PUB-033 | [ACN-Data - adaptive charging network EV charging sessions (Caltech, JPL, office sites)](https://ev.caltech.edu/dataset) | EV charging data | listed only (by hand) | by hand |
| PUB-034 | [Keskin and Catay EVRPTW instances with partial recharge](https://doi.org/10.1016/j.trc.2016.01.013) | E-VRPTW | listed only (by hand) | by hand |
| PUB-035 | [Hiermann et al. electric fleet size and mix VRP with time windows and recharging stations - instances](https://doi.org/10.1016/j.ejor.2016.01.038) | E-FSMFTW | listed only (by hand) | by hand |
| PUB-036 | [RL4CO and RouteFinder - learning-based routing benchmarks and generated instances (Hugging Face)](https://huggingface.co/ai4co) | Learning-based VRP | listed only (by hand) | by hand |

Notes: the Amazon Last Mile dataset is read with `aws s3 sync --no-sign-request`; the adapter measures its size first and refuses above `max_total_mb` (3000), so the repository is never filled by accident. CVRPLIB XML100 (10,000 instances) and XL are listed; they can be fetched with the `cvrplib_site` adapter once its URL scheme is confirmed (raise `id_range`).

**First live runs: go in batches, not with `try`.** A run has a 15-minute limit per source and stops starting new sources after 95 minutes, but small batches are easier to read and fix:

1. `PUB-018,PUB-019,PUB-020,PUB-021,PUB-022,PUB-023,PUB-004,PUB-005` (TSPLIB, OR-Library, MDPLIB: many small files)
2. `PUB-006,PUB-007,PUB-008,PUB-009,PUB-010,PUB-011,PUB-013,PUB-014,PUB-015,PUB-016,PUB-017` (SINTEF zips)
3. `PUB-024,PUB-025,PUB-026` (DIMACS repository, green-VRP pages)
4. `PUB-001` (CVRPLIB by id), then `PUB-012` (Amazon, measures its size first)

Each run prints one line per source and leaves `public-sources-report.md` in the artifact, also when it is cut short.
