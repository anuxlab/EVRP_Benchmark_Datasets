# Access framework (v0.5.0)

One interface to discover, load, validate, lock, cite and export instances from every dataset the repository can parse, with provenance and licence information attached.

```
data/cards/*.json   dataset cards (generated from registry + acquisition/sources.json)
data/evrp.lock.json corpus lock: instance id -> SHA-256
src/evrp_bench/
  model.py       canonical Instance / Node / Vehicle (missing = None, never 0)
  loader.py      list_instances / load / iter_instances (+ filters)
  semantic.py    necessary-condition checks
  cards.py       build / write / check cards
  lock.py        deterministic lock, verify
  export.py      JSON, CVRP-relaxation (VRPLIB), BibTeX
  cli.py         `evrp` command
```

## Instance IDs

`<dataset_id>/<file stem>`, e.g. `EVRP-002/c101C10`. IDs are stable and used by the lockfile and CLI.

## Semantic checks (necessary conditions only)

| Code | Level | Meaning |
|---|---|---|
| `DEMAND_EXCEEDS_CAPACITY` | error | a customer's demand exceeds vehicle capacity |
| `CUSTOMER_UNREACHABLE` | error | no pair of depot-connected charging nodes `a,b` with `rate*(d(a,i)+d(i,b)) <= Q` |
| `TIME_WINDOW_INVERTED` | error | due < ready |
| `TIME_WINDOW_UNREACHABLE` | error | earliest direct arrival exceeds due time |
| `RETURN_AFTER_DEPOT_CLOSES` | error | serve-then-return lower bound exceeds depot due time |
| `NEGATIVE_DEMAND`, `NEGATIVE_SERVICE_TIME`, `NONPOSITIVE_*` | error | invalid values |
| `TOTAL_DEMAND_EXCEEDS_FLEET` | warning | total demand > stated fleet size x capacity |
| `STATIONS_DISCONNECTED` | warning | stations unreachable from the depot through charging nodes |

Distances are unrounded Euclidean; travel time is `d / v` (`v = 1` when the source gives no speed). Passing does **not** establish that a feasible solution exists, and never proves optimality.

## Reproducibility workflow

1. `evrp lock -o evrp.lock.json` and commit it next to a paper's results.
2. `evrp verify evrp.lock.json` in CI or on another machine.
3. Cite with `evrp cite <instance>` and state the repository version (`VERSION`).

## Adding a dataset

1. Add the registry entry and (for remote sources) the `acquisition/sources.json` record.
2. `evrp cards --write` and commit the new card.
3. Acquire through the licence-gated workflow; a reviewed PR adds the files.
4. Implement a parser in `parsers.py`, register its folder in `runner.DATASET_FOLDER_MAP` / `PARSER_ENABLED_DATASETS`, and map it in `cards.PARSERS` and `loader._to_instance`.
5. Add tests with two or three real files; run `evrp validate --semantic`; regenerate `data/evrp.lock.json`.

## VRP-REP pool and variants

| Piece | Where |
|---|---|
| storage | flat in `data/raw/`: `VRPREP_<VARIANT>_<vrprep-id>_<name>.<ext>` (no sub-folders, no metadata files) |
| catalogue | `data/vrprep/catalogue.json` (after `discover`); offline seed `seed_catalogue.json`; variant glossary `variants.json` |
| reader / listing API | `evrp_bench.vrprep`, `evrp_bench.variants` |
| harvester | `scripts/vrprep_harvest.py` + `.github/workflows/vrprep-acquisition.yml` (modes `download`, `discover`, `plan`, `organize`) |

The harvester fetches only datasets VRP-REP lists as public, tries plain HTTP and then a real browser (the site's download links need JavaScript), stores files above `--max-file-mb` gzip-compressed (split into parts above `--part-mb`; nothing is skipped), and commits straight to the branch. The VRP-REP files are not part of `data/evrp.lock.json`.

## Not yet implemented

Network downloads from `evrp pull` (it plans; the acquisition workflow downloads), parsers for the 13 catalogue-only collections, nonlinear-charging checks, solver adapters and a solution checker.


