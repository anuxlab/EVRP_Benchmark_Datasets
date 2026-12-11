#!/usr/bin/env bash
# Commit changes below the given paths in chunks of at most CHUNK_FILES files and push them directly to the branch.
#
#   scripts/commit_chunks.sh "<commit message>" <path> [<path> ...]
#
# Environment: BRANCH (default: $GITHUB_REF_NAME or the current branch), CHUNK_FILES (default 1500).
#
# Order matters: ALL chunks are committed first, so the working tree is clean when `git pull --rebase` runs (it refuses to run
# with unstaged changes, which is what silently stopped the first `organize` run: renames are tracked deletions). The commits are
# then pushed one by one, so no single push is huge. The script FAILS (exit 1) when the push does not succeed.
set -euo pipefail
msg="$1"; shift
branch="${BRANCH:-${GITHUB_REF_NAME:-$(git rev-parse --abbrev-ref HEAD)}}"
chunk="${CHUNK_FILES:-1500}"

git add -A -- "$@"
if git diff --cached --quiet; then echo "Nothing to commit"; exit 0; fi

tmp="$(mktemp -d)"
git -c core.quotepath=false diff --cached --no-renames --name-only > "$tmp/changed.txt"   # --no-renames: list the old path of a renamed file too
git reset -q
split -l "$chunk" "$tmp/changed.txt" "$tmp/chunk_"
for c in "$tmp"/chunk_*; do
  xargs -a "$c" -d '\n' git add -A --
  git commit -q -m "$msg ($(basename "$c"))"
done
if [ -n "$(git status --porcelain --untracked-files=no -- "$@")" ]; then
  echo "ERROR: changes were left uncommitted after chunking" >&2; git status --short -- "$@" | head >&2; exit 1
fi

for attempt in 1 2 3 4; do
  if git pull --rebase --autostash -q origin "$branch"; then
    ok=1
    for sha in $(git rev-list --reverse "origin/$branch..HEAD"); do
      git push -q origin "$sha:refs/heads/$branch" || { ok=0; break; }
    done
    if [ "$ok" = 1 ]; then git log --oneline -n 5; exit 0; fi
  fi
  echo "push attempt $attempt failed; retrying" >&2
  sleep "${RETRY_SLEEP:-5}"
done
echo "ERROR: could not push to $branch - nothing reached the repository" >&2
exit 1
