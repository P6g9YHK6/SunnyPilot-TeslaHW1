#!/usr/bin/env bash
# Puts the website built by compose.mjs (build/site) on the gh-pages branch, which GitHub Pages serves.
# gh-pages only ever holds the built site, so upstream merges never meet it.
#
#   scripts/media/site.sh          commit build/site to gh-pages (local only)
#   git push origin gh-pages       then publish, as a normal fast-forward
#
# Run demo.py, capture.mjs and compose.mjs first.
set -euo pipefail

root=$(git rev-parse --show-toplevel)
site="$root/build/site"
[ -f "$site/index.html" ] || { echo "no build/site: run scripts/media/compose.mjs first" >&2; exit 1; }

work=$(mktemp -d)
trap 'git -C "$root" worktree remove --force "$work" 2>/dev/null || rm -rf "$work"' EXIT

git -C "$root" fetch -q origin gh-pages 2>/dev/null || true
if git -C "$root" rev-parse -q --verify origin/gh-pages >/dev/null; then
  git -C "$root" worktree add -q -B gh-pages "$work" origin/gh-pages
else
  # the first time: a branch with no history of its own
  git -C "$root" worktree add -q --detach "$work"
  git -C "$work" switch -q --orphan gh-pages
fi

find "$work" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
cp -a "$site/." "$work/"
git -C "$work" add -A
if git -C "$work" diff --cached --quiet; then
  echo "gh-pages: nothing changed"
  exit 0
fi
source=$(git -C "$root" rev-parse --short=8 HEAD)
git -C "$work" commit -q -m "docs: Build the website from $source"
echo "gh-pages: committed $(git -C "$work" rev-parse --short=8 HEAD), push with: git push origin gh-pages"
