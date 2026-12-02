# VRP-REP pool

Datasets harvested from [VRP-REP](https://www.vrp-rep.org/) are stored here, **grouped by problem variant**:

```
data/raw/vrp-rep/<VARIANT>/<vrprep-id>_<dataset-slug>/<instance>.xml
data/raw/vrp-rep/<VARIANT>/<vrprep-id>_<dataset-slug>/SOURCE.json     # provenance: URL, archive SHA-256, licence, references
```

- `<VARIANT>` is the upper-case variant code (`CVRP`, `VRPTW`, `MDVRP`, ...). A dataset with several variants is stored once under its first variant and listed under all of them in `data/vrprep/catalogue.json`.
- Instance id: `VRPREP/<VARIANT>/<vrprep-id>/<stem>`.

Fill it with the **VRP-REP bulk acquisition** workflow (`discover`, then `download` in batches), then:

```bash
evrp variants --local            # which variants have local data
evrp by-variant VRPTW            # list local instances of a variant
evrp vrprep instances --variant CVRP --valid-only
```

Run the workflow with `mode=download` (render on). Public datasets are stored; files above 10 MB are skipped and listed in each `SOURCE.json`. See `NOTICE.md` once data has been stored.
