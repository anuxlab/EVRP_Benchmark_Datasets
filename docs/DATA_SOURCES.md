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


## Public sources (0.11.7)

All sources live in `acquisition/public_sources.json`, each with authors, citation and link (the index columns are filled from it). Run them in the **Public datasets** workflow: `all` = verified sources only, `try` = every source that can be downloaded automatically (failures are reported per source and do not stop the others), or a list such as `PUB-001,PUB-013`. "Listed only" entries get an index row with `NA` as local source: their download needs a login, an account or a decision by a person, and their citation text is written from memory and must be confirmed. Files above 50 MB are stored gzip-compressed (split above 90 MB), nothing is skipped. A source with `registry_id` fills the folder of that registry dataset (EVRP-0nn) and has no row of its own. After every download the workflow tidies `data/raw`: extraction markers and already-extracted archives are removed, junk files (`desktop.ini`, `Thumbs.db`, `__MACOSX`) are dropped, and RAR/7z archives are extracted when `7z` is available.

| id | source | variant | how | status |
|---|---|---|---|---|
| PUB-001 | [CVRPLIB - capacitated VRP instance sets with best-known solutions](https://galgos.inf.puc-rio.br/cvrplib/en/cvrp) | CVRP | CVRPLIB site by id | stored in run 8 (752 files) |
| PUB-002 | [CVRPLIB - VRP with time windows instance sets](https://galgos.inf.puc-rio.br/cvrplib/en/vrptw) | VRPTW | listed only (by hand) | by hand |
| PUB-003 | [EURO Meets NeurIPS 2022 Vehicle Routing Competition - real-world VRPTW instances (ORTEC)](https://github.com/ortec/euro-neurips-vrp-2022-quickstart) | VRPTW | Git repository | stored in run 8 (465 files) |
| PUB-004 | [OR-Library - uncapacitated p-median problems (pmed1-pmed40)](https://people.brunel.ac.uk/~mastjjb/jeb/orlib/pmedinfo.html) | p-median | listed files | stored in run 8 (40 files) |
| PUB-005 | [MDPLIB 2.0 - maximum diversity and dispersion (max-min) benchmark instances](https://www.uv.es/rmarti/paper/mdp.html) | p-dispersion | named link | failed in run 8, fixed since (not yet re-run) |
| PUB-006 | [Li & Lim PDPTW benchmark - 100-task instances (56 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | stored in run 8 (56 files) |
| PUB-007 | [Li & Lim PDPTW benchmark - 200-task instances (60 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | stored in run 8 (60 files) |
| PUB-008 | [Li & Lim PDPTW benchmark - 400-task instances (60 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | stored in run 8 (60 files) |
| PUB-009 | [Li & Lim PDPTW benchmark - 600-task instances (60 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | stored in run 8 (60 files) |
| PUB-010 | [Li & Lim PDPTW benchmark - 800-task instances (60 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | stored in run 8 (60 files) |
| PUB-011 | [Li & Lim PDPTW benchmark - 1000-task instances (58 instances, SINTEF TOP)](https://www.sintef.no/projectweb/top/pdptw/li-lim-benchmark/) | PDPTW | links on a page | stored in run 8 (58 files) |
| PUB-012 | [2021 Amazon Last Mile Routing Research Challenge dataset (9,184 real routes, five US metropolit](https://registry.opendata.aws/amazon-last-mile-challenges) | Last-mile routing | public S3 bucket | stored in run 8 (28 files) |
| PUB-013 | [Gehring & Homberger VRPTW benchmark - 200 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/200-customers) | VRPTW | links on a page | stored in run 8 (60 files) |
| PUB-014 | [Gehring & Homberger VRPTW benchmark - 400 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/400-customers) | VRPTW | links on a page | stored in run 8 (60 files) |
| PUB-015 | [Gehring & Homberger VRPTW benchmark - 600 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/600-customers) | VRPTW | links on a page | stored in run 8 (60 files) |
| PUB-016 | [Gehring & Homberger VRPTW benchmark - 800 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/800-customers) | VRPTW | links on a page | stored in run 8 (60 files) |
| PUB-017 | [Gehring & Homberger VRPTW benchmark - 1000 customers (SINTEF TOP)](https://sintef.no/projectweb/top/vrptw/1000-customers) | VRPTW | links on a page | stored in run 8 (60 files) |
| PUB-018 | [TSPLIB95 - symmetric TSP instances](https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/tsp/tspindex.html) | TSPLIB-TSP | links on a page | failed in run 8, fixed since (not yet re-run) |
| PUB-019 | [TSPLIB95 - asymmetric TSP instances](https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/atsp/atspindex.html) | TSPLIB-ATSP | links on a page | failed in run 8, fixed since (not yet re-run) |
| PUB-020 | [TSPLIB95 - sequential ordering instances](https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/sop/sopindex.html) | TSPLIB-SOP | links on a page | failed in run 8, fixed since (not yet re-run) |
| PUB-021 | [TSPLIB95 - capacitated VRP instances](https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/cvrp/cvrpindex.html) | CVRP | links on a page | failed in run 8, fixed since (not yet re-run) |
| PUB-022 | [OR-Library - capacitated VRP, Christofides, Mingozzi and Toth instances (vrpnc1-14)](https://people.brunel.ac.uk/~mastjjb/jeb/orlib/vrpinfo.html) | CVRP | listed files | stored in run 8 (14 files) |
| PUB-023 | [OR-Library - capacitated warehouse location problems (cap41-cap134 and larger)](https://people.brunel.ac.uk/~mastjjb/jeb/orlib/capinfo.html) | Capacitated facility location | listed files | stored in run 8 (40 files) |
| PUB-024 | [12th DIMACS Implementation Challenge - CVRP instances (incl. the new DIMACS 2021 sets), mirror ](https://github.com/laser-ufpb/CVRPController) | CVRP | Git repository | stored in run 8 (143 files) |
| PUB-025 | [Felipe et al. green VRP with multiple recharging technologies and partial recharges - instance ](http://www.mat.ucm.es/~gregoriotd/GVRPen.htm) | E-VRP-MTPR | listed only (by hand) | by hand; fills EVRP-006 |
| PUB-026 | [Green VRP instances without the consecutive-station restriction (Andrade and Usberti, UNICAMP)](https://ic.unicamp.br/~fusberti/problems/gvrp) | G-VRP | links on a page | stored in run 8 (96 files) |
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
| PUB-037 | [NEO Malaga VRP instance library - Capacitated VRP](https://neo.lcc.uma.es/vrp/vrp-instances/capacitated-vrp-instances/) | CVRP | links on a page | stored in run 8 (410 files) |
| PUB-038 | [NEO Malaga VRP instance library - Capacitated VRP with time windows (Breedam, Cordeau, Solomon,](https://neo.lcc.uma.es/vrp/vrp-instances/capacitated-vrp-with-time-windows-instances/) | CVRPTW | links on a page | stored in run 8 (402 files) |
| PUB-039 | [NEO Malaga VRP instance library - Capacitated VRP with pick-up and deliveries and time windows](https://neo.lcc.uma.es/vrp/vrp-instances/capacitated-vrp-with-pick-up-and-deliveries-and-time-windows-instances/) | CVRPPDTW | links on a page | stored in run 8 (98 files) |
| PUB-040 | [NEO Malaga VRP instance library - Multiple depot VRP](https://neo.lcc.uma.es/vrp/vrp-instances/multiple-depot-vrp-instances/) | MDVRP | links on a page | stored in run 8 (67 files) |
| PUB-041 | [NEO Malaga VRP instance library - Multiple depot VRP with time windows](https://neo.lcc.uma.es/vrp/vrp-instances/multiple-depot-vrp-with-time-windows-instances/) | MDVRPTW | links on a page | stored in run 8 (40 files) |
| PUB-042 | [NEO Malaga VRP instance library - Periodic VRP](https://neo.lcc.uma.es/vrp/vrp-instances/periodic-vrp-instances/) | PVRP | links on a page | stored in run 8 (84 files) |
| PUB-043 | [NEO Malaga VRP instance library - Periodic VRP with time windows](https://neo.lcc.uma.es/vrp/vrp-instances/periodic-vrp-with-time-windows/) | PVRPTW | links on a page | stored in run 8 (40 files) |
| PUB-044 | [NEO Malaga VRP instance library - VRP with pick-up and deliveries](https://neo.lcc.uma.es/vrp/vrp-instances/vehicle-routing-problem-with-pick-up-and-deliveries/) | VRPPD | links on a page | stored in run 8 (138 files) |
| PUB-045 | [Goeke-Schneider mixed-fleet EVRPTW-MF](https://data.mendeley.com/datasets/bd7rm5fw6k/1) | EVRPTW-MF | Mendeley Data | stored in run 8 (182 files); fills EVRP-005 |
| PUB-046 | [Akbay et al. expanded two-echelon EVRP dataset](https://zenodo.org/records/14844216) | 2E-EVRP | Zenodo record | stored in run 8 (3004 files); fills EVRP-007 |
| PUB-047 | [V2G and dynamic energy pricing extended EVRPTW](https://data.mendeley.com/datasets/dmnhggw478/1) | EVRPTW-V2G | Mendeley Data | stored in run 8 (71 files); fills EVRP-008 |
| PUB-048 | [Gradient-aware EVRPTW with altitude information](https://data.mendeley.com/datasets/srfdbp2twv/1) | EVRPTW-GR | Mendeley Data | stored in run 8 (144 files); fills EVRP-009 |
| PUB-049 | [Charging-station energy differences](https://data.mendeley.com/datasets/4ktbt29z5x/1) | EVRP heterogeneous station energy | Mendeley Data | stored in run 8 (1 files); fills EVRP-010 |
| PUB-050 | [EVRP with backhauls and time windows under uncertainty (EVRPBTW-USUT)](https://datadryad.org/dataset/doi:10.5061/dryad.6hdr7srbv) | EVRPBTW-USUT | listed only (by hand) | by hand; fills EVRP-011 |
| PUB-051 | [Mixed-fleet VRP with low-emission zones (EVRPTW-derived + Milan case)](https://data.mendeley.com/datasets/np452gmj7f/2) | mixed-fleet EVRP | Mendeley Data | stored in run 8 (3 files); fills EVRP-012 |
| PUB-052 | [EM-DARP electric shuttle demand-responsive routing dataset (adjacent family)](https://zenodo.org/records/23468137) | electric mobility DARP | Zenodo record | stored in run 8 (268 files); fills EVRP-015 |
| PUB-053 | [ESOGU-EVRP-PD-TW dataset - capacitated EVRP with time windows (Eskisehir Osmangazi University c](https://data.mendeley.com/datasets/s88zf59nm9/1) | E-VRPTW | Mendeley Data | stored in run 8 (1 files) |
| PUB-054 | [Bongiovanni et al. electric autonomous dial-a-ride (e-ADARP) instances](https://ac.tuwien.ac.at/resources/90-resource-instances/) | E-DARP | zip archive | failed in run 8, fixed since (not yet re-run) |
| PUB-055 | [Froger et al. EVRP with capacitated charging stations - test instances (120)](https://www.math.u-bordeaux.fr/~afroger001/research.html) | E-VRP-NL-C | listed only (by hand) | by hand; fills EVRP-004 |
| PUB-056 | [Sassi, Cherif and Oulamara - mixed fleet of conventional and electric vehicles with time-depend](https://zenodo.org/records/1099756) | E-VRP (mixed fleet) | listed only (by hand) | by hand |
| PUB-057 | [San Francisco Uber GPS traces used by Bongiovanni (2020) (GitHub dima42/uber-gps-analysis, fold](https://github.com/dima42/uber-gps-analysis/tree/master/gpsdata) | Trip data | listed only (by hand) | by hand |
| PUB-058 | [NYC TLC trip record data (ride-hailing), used by Kullman et al. (2021) for dynamic EV ride-hail](https://www1.nyc.gov/site/tlc/about/tlc-trip-record-data.page) | Trip data | listed only (by hand) | by hand |
| PUB-059 | [Didi Chuxing open trip data (Haikou), used by Yu et al. (2021)](https://outreach.didichuxing.com/research/opendata/) | Trip data | listed only (by hand) | by hand |
| PUB-060 | [TSPLIB95 - Hamiltonian cycle problem instances](https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/hcp/hcpindex.html) | HCP | links on a page | not yet run |
| PUB-061 | [EV Fleet Charging and Allocation Problem (EVFCAP) instance sets (TU Wien AC group)](https://ac.tuwien.ac.at/resources/90-resource-instances/) | EVFCAP | links on a page | not yet run |
| PUB-062 | [EV charging scheduling with SOC-dependent maximum charging power (EVS-SOC) instances (TU Wien A](https://ac.tuwien.ac.at/resources/90-resource-instances/) | EVS-SOC | links on a page | not yet run |
| PUB-063 | [Battery Swapping Station Location Problem (BSSLP) instances for EVTeC 2023 (TU Wien AC group)](https://ac.tuwien.ac.at/resources/90-resource-instances/) | BSSLP | links on a page | not yet run |
| PUB-064 | [Dial-a-ride problem (DARP) instances with format description (TU Wien AC group)](https://ac.tuwien.ac.at/resources/90-resource-instances/) | DARP | links on a page | not yet run |
| PUB-065 | [Periodic VRP with time windows (PVRPTW) instances based on Solomon's sets (TU Wien AC group)](https://ac.tuwien.ac.at/resources/90-resource-instances/) | PVRPTW | links on a page | not yet run |
| PUB-066 | [Larger periodic VRP and periodic TSP instances, 336 to 576 customers (TU Wien AC group)](https://ac.tuwien.ac.at/resources/90-resource-instances/) | PVRP | links on a page | not yet run |
| PUB-067 | [VRP with compartments: modified petrol instances of Derigs et al. (TU Wien AC group)](https://ac.tuwien.ac.at/resources/90-resource-instances/) | VRPC | links on a page | not yet run |
| PUB-068 | [Competitive facility location instances: leader-follower and (r|p)-centroid problems (TU Wien A](https://ac.tuwien.ac.at/resources/90-resource-instances/) | Competitive facility location | links on a page | not yet run |
| PUB-069 | [Multimodal home-healthcare scheduling (MHS) instances based on real-world data (TU Wien AC grou](https://ac.tuwien.ac.at/resources/90-resource-instances/) | MHS | links on a page | not yet run |
| PUB-070 | [Generalized VRP with stochastic demands (GVRPSD) instances (TU Wien AC group)](https://ac.tuwien.ac.at/resources/90-resource-instances/) | GVRPSD | links on a page | not yet run |
| PUB-071 | [Balancing bicycle sharing systems (BBSS) instances based on Citybike Wien data (TU Wien AC grou](https://ac.tuwien.ac.at/resources/90-resource-instances/) | BBSS | links on a page | not yet run |
| PUB-072 | [Districting and routing for security control instances (TU Wien AC group)](https://ac.tuwien.ac.at/resources/90-resource-instances/) | DRPSC | links on a page | not yet run |
| PUB-073 | [Service point distribution problem (SPDP) instances (TU Wien AC group)](https://ac.tuwien.ac.at/resources/90-resource-instances/) | SPDP | links on a page | not yet run |
| PUB-074 | [Dataset of electric autonomous dial-a-ride instances with local energy communities and electric](https://ac.tuwien.ac.at/publication/dataset-of-electric-autonomous-dial-a-ride-instances-with-local-energy-communities-and-electricity-tariffs/) | E-DARP | listed only (by hand) | by hand |

Notes:
- **Amazon Last Mile (PUB-012)** is stored in `data/raw/AMAZON_last-mile/` with the layout of the bucket; the three biggest JSON files are gzip-compressed and split (`travel_times.json.gz.part001` ...), read with `evrp_bench.storage.open_data`.
- **Felipe et al.**: the author page is gone, but the same instances are stored from VRP-REP (dataset 2018-0004).
- **Listed only after run 8:** Dryad (401, needs a token), the Froger page (built by JavaScript), the Sassi Zenodo record (holds only the paper).
- **TU Wien AC group (PUB-054, PUB-061 to PUB-073)**: one instances page with direct links for EV charging and fleet allocation, battery swapping station location, electric dial-a-ride, periodic VRP, dial-a-ride, facility location, bike sharing and more; archives in `.tar.lzma`, `.tar.xz` and `.tar.gz` are extracted.
- Several sources overlap (VRP-REP, the Malaga library, SINTEF, CVRPLIB); the index counts each source, so the same instance can occur in more than one folder.
