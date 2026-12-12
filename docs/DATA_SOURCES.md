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


## Public sources (0.11.6)

All sources live in `acquisition/public_sources.json`, each with authors, citation and link (the index columns are filled from it). Run them in the **Public datasets** workflow: `all` = verified sources only, `try` = every source that can be downloaded automatically (failures are reported per source and do not stop the others), or a list such as `PUB-001,PUB-013`. "Listed only" entries get an index row with `NA` as local source: their download needs a login, an account or a decision by a person, and their citation text is written from memory and must be confirmed. Files above 50 MB are stored gzip-compressed (split above 90 MB), nothing is skipped. A source with `registry_id` fills the folder of that registry dataset (EVRP-0nn) and has no row of its own.

| id | source | variant | how | status |
|---|---|---|---|---|
| PUB-001 | [CVRPLIB - capacitated VRP instance sets with best-known solutions](https://galgos.inf.puc-rio.br/cvrplib/en/cvrp) | CVRP | CVRPLIB site by id | stored (run of 2026-12-12) |
| PUB-002 | [CVRPLIB - VRP with time windows instance sets](https://galgos.inf.puc-rio.br/cvrplib/en/vrptw) | VRPTW | listed only (by hand) | by hand |
| PUB-003 | [EURO Meets NeurIPS 2022 Vehicle Routing Competition - real-world VRPTW instances (ORTEC)](https://github.com/ortec/euro-neurips-vrp-2022-quickstart) | VRPTW | Git repository | stored (run of 2026-12-12) |
| PUB-004 | [OR-Library - uncapacitated p-median problems (pmed1-pmed40)](https://people.brunel.ac.uk/~mastjjb/jeb/orlib/pmedinfo.html) | p-median | listed files | stored (run of 2026-12-12) |
| PUB-005 | [MDPLIB 2.0 - maximum diversity and dispersion (max-min) benchmark instances](https://www.uv.es/rmarti/paper/mdp.html) | p-dispersion | named link | not yet run live |
| PUB-006 | [Li & Lim PDPTW benchmark - 100-task instances (56 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | not yet run live |
| PUB-007 | [Li & Lim PDPTW benchmark - 200-task instances (60 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | not yet run live |
| PUB-008 | [Li & Lim PDPTW benchmark - 400-task instances (60 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | not yet run live |
| PUB-009 | [Li & Lim PDPTW benchmark - 600-task instances (60 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | not yet run live |
| PUB-010 | [Li & Lim PDPTW benchmark - 800-task instances (60 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | not yet run live |
| PUB-011 | [Li & Lim PDPTW benchmark - 1000-task instances (58 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | not yet run live |
| PUB-012 | [2021 Amazon Last Mile Routing Research Challenge dataset (9,184 real routes, five US metropolit](https://registry.opendata.aws/amazon-last-mile-challenges) | Last-mile routing | public S3 bucket | not yet run live |
| PUB-013 | [Gehring & Homberger VRPTW benchmark - 200 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/200-customers) | VRPTW | links on a page | stored (run of 2026-12-12) |
| PUB-014 | [Gehring & Homberger VRPTW benchmark - 400 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/400-customers) | VRPTW | links on a page | stored (run of 2026-12-12) |
| PUB-015 | [Gehring & Homberger VRPTW benchmark - 600 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/600-customers) | VRPTW | links on a page | stored (run of 2026-12-12) |
| PUB-016 | [Gehring & Homberger VRPTW benchmark - 800 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/800-customers) | VRPTW | links on a page | stored (run of 2026-12-12) |
| PUB-017 | [Gehring & Homberger VRPTW benchmark - 1000 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/1000-customers) | VRPTW | links on a page | stored (run of 2026-12-12) |
| PUB-018 | [TSPLIB95 - symmetric TSP instances](https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/tsp/) | TSPLIB-TSP | links on a page | not yet run live |
| PUB-019 | [TSPLIB95 - asymmetric TSP instances](https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/atsp/) | TSPLIB-ATSP | links on a page | not yet run live |
| PUB-020 | [TSPLIB95 - sequential ordering instances](https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/sop/) | TSPLIB-SOP | links on a page | not yet run live |
| PUB-021 | [TSPLIB95 - capacitated VRP instances](https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/vrp/) | CVRP | links on a page | not yet run live |
| PUB-022 | [OR-Library - capacitated VRP, Christofides, Mingozzi and Toth instances (vrpnc1-14)](https://people.brunel.ac.uk/~mastjjb/jeb/orlib/vrpinfo.html) | CVRP | listed files | stored (run of 2026-12-12) |
| PUB-023 | [OR-Library - capacitated warehouse location problems (cap41-cap134 and larger)](https://people.brunel.ac.uk/~mastjjb/jeb/orlib/capinfo.html) | Capacitated facility location | listed files | not yet run live |
| PUB-024 | [12th DIMACS Implementation Challenge - CVRP instances (incl. the new DIMACS 2021 sets), mirror ](https://github.com/laser-ufpb/CVRPController) | CVRP | Git repository | stored (run of 2026-12-12) |
| PUB-025 | [Felipe et al. green VRP with multiple recharging technologies and partial recharges - instance ](http://www.mat.ucm.es/~gregoriotd/GVRPen.htm) | E-VRP-MTPR | listed only (by hand) | by hand; fills EVRP-006 |
| PUB-026 | [Green VRP instances without the consecutive-station restriction (Andrade and Usberti, UNICAMP)](https://ic.unicamp.br/~fusberti/problems/gvrp) | G-VRP | links on a page | stored (run of 2026-12-12) |
| PUB-027 | [Cordeau and Laporte dial-a-ride (DARP) benchmark instances](http://neumann.hec.ca/chairedistributique/data/darp/) | DARP | listed only (by hand) | by hand |
| PUB-028 | [Prodhon location-routing problem (LRP) instances](http://prodhonc.free.fr/Instances/instances_us.htm) | LRP | listed only (by hand) | by hand |
| PUB-029 | [Archetti et al. inventory routing problem (IRP) instances](http://or-brescia.unibs.it/instances) | IRP | listed only (by hand) | by hand |
| PUB-030 | [CARPLIB - capacitated arc routing benchmark sets (Belenguer and Benavent and others)](https://www.uv.es/belengue/carp.html) | CARP | listed only (by hand) | by hand |
| PUB-031 | [CVRPLIB XML100 - 10,000 CVRP instances with optimal solutions](https://galgos.inf.puc-rio.br/cvrplib/en/xml100) | CVRP | listed only (by hand) | by hand |
| PUB-032 | [CVRPLIB XL - large-scale CVRP instances (up to 10,000 customers)](https://galgos.inf.puc-rio.br/cvrplib/uploads/files/report.pdf) | CVRP | listed only (by hand) | by hand |
| PUB-033 | [ACN-Data - adaptive charging network EV charging sessions (Caltech, JPL, office sites)](https://ev.caltech.edu/dataset) | EV charging data | listed only (by hand) | by hand |
| PUB-034 | [Keskin and Catay EVRPTW instances with partial recharge](https://doi.org/10.1016/j.trc.2016.01.013) | E-VRPTW | listed only (by hand) | by hand |
| PUB-035 | [Hiermann et al. electric fleet size and mix VRP with time windows and recharging stations - ins](https://doi.org/10.1016/j.ejor.2016.01.038) | E-FSMFTW | listed only (by hand) | by hand |
| PUB-036 | [RL4CO and RouteFinder - learning-based routing benchmarks and generated instances (Hugging Face](https://huggingface.co/ai4co) | Learning-based VRP | listed only (by hand) | by hand |
| PUB-037 | [NEO Malaga VRP instance library - Capacitated VRP](https://neo.lcc.uma.es/vrp/vrp-instances/capacitated-vrp-instances/) | CVRP | links on a page | not yet run live |
| PUB-038 | [NEO Malaga VRP instance library - Capacitated VRP with time windows (Breedam, Cordeau, Solomon,](https://neo.lcc.uma.es/vrp/vrp-instances/capacitated-vrp-with-time-windows-instances/) | CVRPTW | links on a page | not yet run live |
| PUB-039 | [NEO Malaga VRP instance library - Capacitated VRP with pick-up and deliveries and time windows](https://neo.lcc.uma.es/vrp/vrp-instances/capacitated-vrp-with-pick-up-and-deliveries-and-time-windows-instances/) | CVRPPDTW | links on a page | not yet run live |
| PUB-040 | [NEO Malaga VRP instance library - Multiple depot VRP](https://neo.lcc.uma.es/vrp/vrp-instances/multiple-depot-vrp-instances/) | MDVRP | links on a page | not yet run live |
| PUB-041 | [NEO Malaga VRP instance library - Multiple depot VRP with time windows](https://neo.lcc.uma.es/vrp/vrp-instances/multiple-depot-vrp-with-time-windows-instances/) | MDVRPTW | links on a page | not yet run live |
| PUB-042 | [NEO Malaga VRP instance library - Periodic VRP](https://neo.lcc.uma.es/vrp/vrp-instances/periodic-vrp-instances/) | PVRP | links on a page | not yet run live |
| PUB-043 | [NEO Malaga VRP instance library - Periodic VRP with time windows](https://neo.lcc.uma.es/vrp/vrp-instances/periodic-vrp-with-time-windows/) | PVRPTW | links on a page | not yet run live |
| PUB-044 | [NEO Malaga VRP instance library - VRP with pick-up and deliveries](https://neo.lcc.uma.es/vrp/vrp-instances/vehicle-routing-problem-with-pick-up-and-deliveries/) | VRPPD | links on a page | not yet run live |
| PUB-045 | [Goeke-Schneider mixed-fleet EVRPTW-MF](https://data.mendeley.com/datasets/bd7rm5fw6k/1) | EVRPTW-MF | Mendeley Data | not yet run live; fills EVRP-005 |
| PUB-046 | [Akbay et al. expanded two-echelon EVRP dataset](https://zenodo.org/records/14844216) | 2E-EVRP | Zenodo record | not yet run live; fills EVRP-007 |
| PUB-047 | [V2G and dynamic energy pricing extended EVRPTW](https://data.mendeley.com/datasets/dmnhggw478/1) | EVRPTW-V2G | Mendeley Data | not yet run live; fills EVRP-008 |
| PUB-048 | [Gradient-aware EVRPTW with altitude information](https://data.mendeley.com/datasets/srfdbp2twv/1) | EVRPTW-GR | Mendeley Data | not yet run live; fills EVRP-009 |
| PUB-049 | [Charging-station energy differences](https://data.mendeley.com/datasets/4ktbt29z5x/1) | EVRP heterogeneous station energy | Mendeley Data | not yet run live; fills EVRP-010 |
| PUB-050 | [EVRP with backhauls and time windows under uncertainty (EVRPBTW-USUT)](https://datadryad.org/dataset/doi:10.5061/dryad.6hdr7srbv) | EVRPBTW-USUT | Dryad | not yet run live; fills EVRP-011 |
| PUB-051 | [Mixed-fleet VRP with low-emission zones (EVRPTW-derived + Milan case)](https://data.mendeley.com/datasets/np452gmj7f/2) | mixed-fleet EVRP | Mendeley Data | not yet run live; fills EVRP-012 |
| PUB-052 | [EM-DARP electric shuttle demand-responsive routing dataset (adjacent family)](https://zenodo.org/records/23468137) | electric mobility DARP | Zenodo record | not yet run live; fills EVRP-015 |
| PUB-053 | [ESOGU-EVRP-PD-TW dataset - capacitated EVRP with time windows (Eskisehir Osmangazi University c](https://data.mendeley.com/datasets/s88zf59nm9/1) | E-VRPTW | Mendeley Data | not yet run live |
| PUB-054 | [Bongiovanni et al. electric autonomous dial-a-ride (e-ADARP) instances](https://luts.epfl.ch/wp-content/uploads/2019/03/e_ADARP_archive.zip) | E-DARP | zip archive | not yet run live |
| PUB-055 | [Froger et al. EVRP with capacitated charging stations - test instances (120)](https://www.math.u-bordeaux.fr/~afroger001/research.html) | E-VRP-NL-C | links on a page | not yet run live; fills EVRP-004 |
| PUB-056 | [Sassi, Cherif and Oulamara - mixed fleet of conventional and electric vehicles with time-depend](https://zenodo.org/records/1099756) | E-VRP (mixed fleet) | Zenodo record | not yet run live |
| PUB-057 | [San Francisco Uber GPS traces used by Bongiovanni (2020) (GitHub dima42/uber-gps-analysis, fold](https://github.com/dima42/uber-gps-analysis/tree/master/gpsdata) | Trip data | listed only (by hand) | by hand |
| PUB-058 | [NYC TLC trip record data (ride-hailing), used by Kullman et al. (2021) for dynamic EV ride-hail](https://www1.nyc.gov/site/tlc/about/tlc-trip-record-data.page) | Trip data | listed only (by hand) | by hand |
| PUB-059 | [Didi Chuxing open trip data (Haikou), used by Yu et al. (2021)](https://outreach.didichuxing.com/research/opendata/) | Trip data | listed only (by hand) | by hand |

Notes:
- **Amazon Last Mile (PUB-012)** is read with `aws s3 sync --no-sign-request` into `data/raw/AMAZON_last-mile/`, keeping the layout of the bucket under the prefix (`almrrc2021-data-training/...`); the adapter logs the size of every sub-folder first and refuses above `max_total_mb` (now 3500, the bucket holds 3,184 MB). Files above 50 MB become `name.json.gz` (or `.gz.part001` ...), so the repository grows by far less than the 3.2 GB of JSON. Use `include` (glob patterns) to take only part of it.
- **Felipe et al. (PUB-025)**: the author page is gone, but the same instances are stored from VRP-REP (dataset 2018-0004).
- **Mendeley, Zenodo and Dryad adapters** (PUB-045 to PUB-053) use the public download paths of those hosts without an account; the log says which path worked.
- Several sources overlap (VRP-REP, the Malaga library, SINTEF, CVRPLIB); the index counts each source, so the same instance can occur in more than one folder. A cross-reference between them is on the backlog.

**Order for the next runs.** One run with `try` now takes about 15 to 25 minutes. If you prefer batches: (1) `PUB-006,PUB-007,PUB-008,PUB-009,PUB-010,PUB-011,PUB-018,PUB-019,PUB-020,PUB-021,PUB-023,PUB-005`; (2) `PUB-037,PUB-038,PUB-039,PUB-040,PUB-041,PUB-042,PUB-043,PUB-044` (Malaga library); (3) `PUB-045,PUB-046,PUB-047,PUB-048,PUB-049,PUB-050,PUB-051,PUB-052,PUB-053,PUB-054,PUB-055,PUB-056` (EV datasets); (4) `PUB-012` (Amazon).
