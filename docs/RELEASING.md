# Releasing to PyPI

The package is published as **`evrp-benchmark-datasets`** (import name `evrp_bench`, command `evrp`). Users install it with

```bash
pip install evrp-benchmark-datasets
evrp fetch EVRP-002        # downloads the data files from GitHub into a local folder
evrp variants --local
```

The package contains only code. The data stays in this repository; `evrp fetch` downloads what the user asks for.

## What is needed

| Requirement | Status |
|---|---|
| Package metadata (`pyproject.toml`): name, version, description, licence, Python versions, links, command | done |
| One version number (`VERSION` file; `pyproject.toml` reads it) | done |
| README shown on the PyPI page | done (`README.md`) |
| No runtime dependencies | done |
| Unique project name on PyPI | **check once** (below) |
| PyPI and TestPyPI accounts with two-factor login | you |
| Trusted Publishing set up on both | you (below) |
| GitHub Environments `pypi` and `testpypi` with *required reviewers* | you (below) |

## One-time setup (about 15 minutes)

1. **Check the name.** Open `https://pypi.org/project/evrp-benchmark-datasets/`. "Not Found" means it is free. If it is taken, change `name` in `pyproject.toml` (and `evrp-benchmark-datasets` in `src/evrp_bench/cli.py`, `docs`, README).
2. **Create accounts** on <https://pypi.org> and <https://test.pypi.org> and switch on two-factor authentication.
3. **Trusted Publishing** (no password or token is ever stored): on each site open *Your account → Publishing → Add a new pending publisher* and enter

   | Field | Value |
   |---|---|
   | PyPI project name | `evrp-benchmark-datasets` |
   | Owner | `anuxlab` |
   | Repository | `EVRP_Benchmark_Datasets` |
   | Workflow name | `release.yml` |
   | Environment name | `pypi` (on test.pypi.org: `testpypi`) |

4. **Environments with approval.** In the GitHub repository: *Settings → Environments → New environment*, create `testpypi` and `pypi`. In each, tick **Required reviewers** and add yourself, and under *Deployment branches* choose **Selected branches → main**. Create them **before** the first run: an environment that does not exist is created automatically without protection.
5. **Who can run workflows.** *Settings → Actions → General*: keep "Fork pull request workflows → Require approval for all outside collaborators", and leave workflow permissions on read-only by default (the release workflow asks for what it needs).

## Releasing

1. Update `CHANGELOG.md` and bump `VERSION` (for example `0.9.0`) on `main`.
2. *Actions → Release to PyPI (maintainer only) → Run workflow*: target `testpypi`, type the version, run. Approve the deployment when GitHub asks.
3. Try it: `pip install -i https://test.pypi.org/simple/ evrp-benchmark-datasets`.
4. Run it again with target `pypi` (tick *GitHub release* to also create the tag and release notes), approve, done.

PyPI never allows the same version twice, so every release needs a new `VERSION`.

## Why the public cannot run it

- The workflow has **no automatic trigger** (no push, pull request, release or schedule); it only starts by hand.
- GitHub lets only people with write access start a manual run, and the first job additionally checks `github.actor == github.repository_owner`.
- The publish job runs in an Environment with **required reviewers**, so every release needs an approval click.
- PyPI trusts only this repository, this workflow file and this environment name; forks cannot publish.
- There are no stored tokens or passwords to leak.

`tests/test_packaging.py` fails if someone adds an automatic trigger, removes the owner check or the environment, or stores a token in the release workflow.

## Other places to publish

| Index | Why | Effort |
|---|---|---|
| **TestPyPI** | safe rehearsal before every real release | included in the workflow |
| **GitHub Releases** | tagged versions with the built files and release notes | included (tick the box) |
| **Zenodo** (<https://zenodo.org>) | gives every release a **DOI** that researchers can cite; connect the repository once in Zenodo and each GitHub Release is archived automatically | 10 minutes |
| **conda-forge** | `conda install` for the scientific community; needs a "feedstock" pull request reviewed by volunteers | a few hours once, then automatic |
| **Anaconda.org own channel** | conda users without waiting for conda-forge | optional |
| **Software Heritage / CITATION.cff** | long-term archive and a "Cite this repository" button (update `CITATION.cff` with each release) | small |
| Read the Docs / GitHub Pages | a documentation site from the wiki content | optional |

GitHub Packages does not host Python packages, so PyPI (plus TestPyPI) is the right home; add Zenodo for the DOI and conda-forge when users ask for it.

## Building locally (to check)

```bash
pip install build twine
python -m build
python -m twine check --strict dist/*
```
