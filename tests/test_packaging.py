"""Packaging metadata and the release safeguards (the release workflow must not be runnable by the public)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_pyproject_metadata():
    try:
        import tomllib
    except ImportError:                                  # Python 3.10: the text checks below still run
        tomllib = None
    text = (ROOT / "pyproject.toml").read_text()
    if tomllib:
        p = tomllib.loads(text)
        proj = p["project"]
        assert proj["name"] == "evrp-benchmark-datasets" and "version" in proj["dynamic"] and proj["dependencies"] == []
        assert proj["scripts"]["evrp"] == "evrp_bench.cli:main" and proj["readme"] == "README.md"
        assert proj["requires-python"] == ">=3.10" and p["tool"]["setuptools"]["dynamic"]["version"]["file"] == ["VERSION"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", (ROOT / "VERSION").read_text().strip())


def test_sdist_manifest_leaves_the_raw_data_out():
    m = (ROOT / "MANIFEST.in").read_text()
    assert "prune data/raw" in m and "include VERSION" in m


def triggers(workflow_text: str) -> set:
    """Top-level keys under `on:` (comments and input names are not triggers)."""
    block = ("\n" + workflow_text).split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
    return set(re.findall(r"^  ([a-z_]+):", block, flags=re.M))


def test_release_workflow_cannot_be_started_by_the_public():
    w = (ROOT / ".github/workflows/release.yml").read_text()
    assert triggers(w) == {"workflow_dispatch"}                                               # no automatic triggers at all
    assert "github.actor == github.repository_owner" in w                                    # owner-only guard
    assert "environment:" in w and "id-token: write" in w                                    # approval gate + Trusted Publishing
    assert "PYPI_API_TOKEN" not in w and "password:" not in w                                # no stored secrets
    assert "confirm_version" in w and "twine check" in w and "PYTHONPATH=src python -m pytest" in w
    publish = w.split("  publish:")[1].split("  github-release:")[0]
    assert "needs: build" in publish and "inputs.target" in publish


def test_trigger_detector_sees_real_triggers_but_not_input_names():
    assert triggers("name: x\non:\n  workflow_dispatch:\n    inputs:\n      github_release:\n        type: boolean\npermissions:\n") == {"workflow_dispatch"}
    assert triggers("on:\n  push:\n    branches: [main]\n  workflow_dispatch:\npermissions:\n") == {"push", "workflow_dispatch"}


def test_every_workflow_that_publishes_or_writes_is_manual():
    for f in (ROOT / ".github/workflows").glob("*.yml"):
        w = f.read_text()
        if "contents: write" in w or "id-token: write" in w:
            assert "workflow_dispatch" in w.split("jobs:")[0], f.name
