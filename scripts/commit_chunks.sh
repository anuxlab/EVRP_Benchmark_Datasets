#!/usr/bin/env bash
# Commit changes below the given paths in chunks of at most CHUNK_FILES files and push them directly to the branch.
#
#   scripts/commit_chunks.sh "<commit message>" <path> [<path> ...]
#
# Environment: BRANCH (default: $GITHUB_REF_NAME or the current branch), CHUNK_FILES (default 1500), RETRY_SLEEP (default 5).
#
# Order matters: ALL chunks are committed first, so the working tree is clean when `git pull --rebase` runs (it refuses to run
# with unstaged changes, which is what silently stopped the first `organize` run: renames are tracked deletions). The commits are
# then pushed one by one, so no single push is huge. The script FAILS (exit 1) when the push does not succeed, and it prints what it
# did: what changed, every commit and push with timings, and a final check that the remote branch contains the pushed commit.
set -euo pipefail
msg="$1"; shift
branch="${BRANCH:-${GITHUB_REF_NAME:-$(git rev-parse --abbrev-ref HEAD)}}"
chunk="${CHUNK_FILES:-1500}"
say() { echo "$(date -u +%H:%M:%S) commit_chunks: $*"; }
summary() { if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then echo "$*" >> "$GITHUB_STEP_SUMMARY"; fi; }

base_sha="$(git rev-parse HEAD)"
say "branch=$branch chunk=$chunk files, starting at ${base_sha:0:12}; paths: $*"
git add -A -- "$@"
if git diff --cached --quiet; then say "Nothing to commit"; summary "**Commit step:** nothing to commit."; exit 0; fi

tmp="$(mktemp -d)"
git -c core.quotepath=false diff --cached --no-renames --name-only > "$tmp/changed.txt"   # --no-renames: list the old path of a renamed file too
total="$(wc -l < "$tmp/changed.txt" | tr -d ' ')"
status_counts="$(git diff --cached --no-renames --name-status | cut -f1 | sort | uniq -c | awk '{printf "%s %s, ", $1, ($2=="A"?"added":($2=="M"?"modified":($2=="D"?"deleted":$2)))}' | sed 's/, $//')"
bytes="$( (git diff --cached --no-renames --name-only --diff-filter=AM | xargs -d '\n' -r du -cb 2>/dev/null || true) | tail -1 | cut -f1)"
say "changed files: $total ($status_counts); added/changed data: $(( ${bytes:-0} / 1048576 )) MB"
say "where (top folders):"
(cut -d/ -f1-3 "$tmp/changed.txt" | sort | uniq -c | sort -rn | head -12 | sed 's/^/    /') || true

git reset -q
split -l "$chunk" "$tmp/changed.txt" "$tmp/chunk_"
n_chunks="$(ls "$tmp"/chunk_* | wc -l | tr -d ' ')"
i=0
for c in "$tmp"/chunk_*; do
  i=$((i + 1))
  xargs -a "$c" -d '\n' git add -A --
  git commit -q -m "$msg ($(basename "$c"))"
  say "committed $i/$n_chunks: $(git rev-parse --short HEAD), $(wc -l < "$c" | tr -d ' ') files"
done
if [ -n "$(git status --porcelain --untracked-files=no -- "$@")" ]; then
  echo "ERROR: changes were left uncommitted after chunking" >&2; git status --short -- "$@" | head >&2; exit 1
fi

for attempt in 1 2 3 4; do
  say "push attempt $attempt: pull --rebase from origin/$branch"
  if git pull --rebase --autostash -q origin "$branch"; then
    ok=1
    shas="$(git rev-list --reverse "origin/$branch..HEAD")"
    count="$(echo "$shas" | grep -c . || true)"
    say "$count commit(s) to push"
    k=0
    for sha in $shas; do
      k=$((k + 1)); t0=$SECONDS
      if git push -q origin "$sha:refs/heads/$branch"; then
        say "pushed $k/$count: ${sha:0:12} in $((SECONDS - t0))s"
      else
        say "push of ${sha:0:12} FAILED after $((SECONDS - t0))s"; ok=0; break
      fi
    done
    if [ "$ok" = 1 ]; then
      remote="$(git ls-remote origin "refs/heads/$branch" | cut -f1)"
      head="$(git rev-parse HEAD)"
      if [ "$remote" = "$head" ]; then say "verified: origin/$branch is at ${head:0:12}, the last commit pushed"; verdict="origin/$branch is at \`${head:0:12}\`"
      else say "WARNING: origin/$branch is at ${remote:0:12}, not ${head:0:12} (someone pushed in between; our commits are in the history)"; verdict="origin/$branch moved on to \`${remote:0:12}\` after our push"; fi
      git log --oneline -n 5
      summary "**Commit step:** pushed $count commit(s): $status_counts; $(( ${bytes:-0} / 1048576 )) MB; $verdict."
      exit 0
    fi
  else
    say "pull --rebase failed"
  fi
  say "push attempt $attempt failed; retrying in ${RETRY_SLEEP:-5}s"
  sleep "${RETRY_SLEEP:-5}"
done
echo "ERROR: could not push to $branch - nothing reached the repository" >&2
summary "**Commit step: FAILED** - could not push to $branch, nothing reached the repository."
exit 1
