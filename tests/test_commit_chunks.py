"""scripts/commit_chunks.sh against local Git repositories (a bare 'origin' and clones), including the case that broke the first
`organize` run on GitHub: renaming folders = tracked deletions + new files, which made `git pull --rebase` refuse to run."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "commit_chunks.sh"
pytestmark = pytest.mark.skipif(shutil.which("git") is None or shutil.which("bash") is None, reason="needs git and bash")


def git(cwd, *a, check=True):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=check)


def setup(tmp_path, n=40):
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    work = tmp_path / "work"
    git(tmp_path, "clone", "-q", str(origin), str(work))
    for k, v in (("user.name", "t"), ("user.email", "t@t")):
        git(work, "config", k, v)
    git(work, "checkout", "-q", "-B", "main")
    (work / "data/raw/A_dataset").mkdir(parents=True)
    for i in range(n):
        (work / f"data/raw/A_dataset/f{i}.xml").write_text(str(i))
    (work / "README.md").write_text("v1")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "init")
    git(work, "push", "-q", "origin", "main")
    return origin, work


def run(work, *paths, chunk=7, **env):
    e = {**os.environ, "CHUNK_FILES": str(chunk), "BRANCH": "main", "RETRY_SLEEP": "0", **env}
    return subprocess.run(["bash", str(SCRIPT), "msg", *paths], cwd=work, capture_output=True, text=True, env=e)


def remote_files(origin):
    return sorted(git(origin, "ls-tree", "-r", "--name-only", "main").stdout.split())


def test_a_folder_rename_is_pushed_in_chunks(tmp_path):
    origin, work = setup(tmp_path)
    (work / "data/raw/A_dataset").rename(work / "data/raw/A_readable")        # tracked deletions + new files
    (work / "README.md").write_text("v2")                                      # a tracked modification
    r = run(work, "data/raw", "README.md")
    assert r.returncode == 0, r.stderr
    files = remote_files(origin)
    assert files == sorted(["README.md"] + [f"data/raw/A_readable/f{i}.xml" for i in range(40)])
    assert int(git(origin, "rev-list", "--count", "main").stdout) >= 1 + 80 // 7   # many small commits, not one big one
    assert git(work, "status", "--porcelain").stdout == ""


def test_the_push_survives_a_commit_made_on_the_remote_meanwhile(tmp_path):
    origin, work = setup(tmp_path)
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(origin), str(other))
    for k, v in (("user.name", "o"), ("user.email", "o@o")):
        git(other, "config", k, v)
    (other / "NOTES.md").write_text("manual edit")
    git(other, "add", "-A"); git(other, "commit", "-q", "-m", "manual"); git(other, "push", "-q", "origin", "main")
    (work / "data/raw/B_new").mkdir()
    for i in range(20):
        (work / f"data/raw/B_new/g{i}.xml").write_text("x")
    r = run(work, "data/raw")
    assert r.returncode == 0, r.stderr
    files = remote_files(origin)
    assert "NOTES.md" in files and sum(f.startswith("data/raw/B_new/") for f in files) == 20


def test_nothing_to_commit_is_not_an_error(tmp_path):
    origin, work = setup(tmp_path)
    r = run(work, "data/raw", "README.md")
    assert r.returncode == 0 and "Nothing to commit" in r.stdout


def test_a_failed_push_fails_the_step(tmp_path):
    origin, work = setup(tmp_path)
    (work / "data/raw/C").mkdir()
    (work / "data/raw/C/x.xml").write_text("x")
    git(work, "remote", "set-url", "origin", str(tmp_path / "does-not-exist.git"))
    r = run(work, "data/raw")
    assert r.returncode != 0 and "could not push" in r.stderr


def test_the_output_says_what_changed_what_was_pushed_and_verifies_the_remote(tmp_path):
    origin, work = setup(tmp_path)
    (work / "data/raw/A_dataset").rename(work / "data/raw/A_readable")
    (work / "README.md").write_text("v2")
    summary = tmp_path / "summary.md"
    r = run(work, "data/raw", "README.md", GITHUB_STEP_SUMMARY=str(summary))
    assert r.returncode == 0, r.stderr
    out = r.stdout
    assert "changed files: 81 (40 added, 40 deleted, 1 modified)" in out
    assert "committed 1/" in out and "pushed 1/" in out and "commit(s) to push" in out
    assert "verified: origin/main is at" in out
    head = git(work, "rev-parse", "--short=12", "HEAD").stdout.strip()
    assert head in out and head in summary.read_text()
    assert "Commit step:** pushed" in summary.read_text()
    assert "data/raw/A_readable" in out                                 # the top folders that changed are listed


def test_the_summary_records_a_failed_push(tmp_path):
    origin, work = setup(tmp_path)
    (work / "data/raw/C").mkdir()
    (work / "data/raw/C/x.xml").write_text("x")
    git(work, "remote", "set-url", "origin", str(tmp_path / "does-not-exist.git"))
    summary = tmp_path / "summary.md"
    r = run(work, "data/raw", GITHUB_STEP_SUMMARY=str(summary))
    assert r.returncode != 0 and "FAILED" in summary.read_text() and "push attempt 1 failed" in r.stdout
