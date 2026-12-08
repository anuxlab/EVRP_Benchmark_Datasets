# Maintenance: dataset folders and cleaning up earlier data commits

## Where VRP-REP files live now

One folder per dataset, directly under `data/raw/`, named so that it can be recognised at a glance:

```text
data/raw/VRPREP_<VARIANT>_<vrprep-id>_<dataset-slug>/<file>.<ext>
e.g.  data/raw/VRPREP_VRPTW_2014-0012_solomon-100/C101.xml
```

Earlier versions stored the same files directly in `data/raw/` (`VRPREP_<VARIANT>_<id>_<name>.<ext>`, runs of the *VRP-REP data* workflow that produced commits named `data: VRP-REP download (run ..., chunk_aa ... chunk_ae)`), and before that in `data/raw/vrp-rep/<VARIANT>/<id>_<slug>/`.

## Option 1 (recommended): move the files into folders - no re-download, no history rewrite

Run **Actions → VRP-REP data → Run workflow** with `mode = organize`. It moves every earlier file into its dataset folder, deletes the metadata files of the earlier layouts, rebuilds `data/dataset_index.csv` / `.json` and the README badges, and commits. Git records the moves as renames of the same files, so the repository does not grow, and nothing has to be downloaded again. It can be run repeatedly.

The commits listed in the history stay (they are simply history), but they no longer describe what is in `data/raw/`.

## Option 2: remove those commits from the branch history

Use this only if you really want the five `chunk_aa ... chunk_ae` commits of run 47208419176 gone from the history. It **rewrites the branch**: it needs a force-push, so any clone made before must be re-cloned, and if branch protection forbids force-pushes you have to allow them temporarily. After the force-push the old commits are no longer on `main`, but GitHub keeps unreachable objects for a while (and anyone who cloned earlier still has them); contact GitHub Support if they must be purged completely.

These steps were tested on a copy of this situation (five consecutive commits followed by later work):

```bash
git clone https://github.com/anuxlab/EVRP_Benchmark_Datasets.git
cd EVRP_Benchmark_Datasets
git switch main && git pull

# 1. a local safety copy - do NOT push it
git branch backup-before-cleanup

# 2. the commits to remove: oldest = chunk_aa, newest = chunk_ae
OLDEST=38a56363cae065a8fdb78f2ccb3db2b41f06939b      # data: VRP-REP download (run 47208419176, chunk_aa)
NEWEST=d6e8ca8d5a81557cc90c61f4b3f51feb16e4168a      # data: VRP-REP download (run 47208419176, chunk_ae)
git log --oneline $OLDEST^..$NEWEST                   # must list exactly the five chunk commits; stop if it does not

# 3. replay everything that came after them onto the commit before them (this drops the five)
git rebase --onto $OLDEST^ $NEWEST main

# 4. check, then publish
git log --oneline | head
git push --force-with-lease origin main
```

If the five commits are not next to each other (other commits in between), or you are unsure, use `git rebase -i $OLDEST^` and delete the five `pick` lines instead.

Afterwards run the workflow with `mode = download` to fetch the datasets again into the folder layout; it also refreshes the index and badges.

**Safer variant without rewriting history:** `git revert --no-edit -n $OLDEST^..$NEWEST && git commit -m "Remove chunked VRP-REP files"` - the files disappear from the branch, the commits remain in history.

Do **not** combine the two options: if you remove the commits (Option 2) there is nothing left for `organize` to move, and the other way round the commits are still the same data in folders.

## After any change to the data

```bash
evrp index --write      # rebuild the index and the README badges (the workflows do this for you)
```

The index only fills cells that say `NA` and never overwrites text that a person wrote.
