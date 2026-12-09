#!/usr/bin/env bash
# Put the repo back to the start of the demo so you can rehearse again.
# Deletes issues created from the Dec 7 meeting and resets local files to the demo-start branch.
set -euo pipefail
for n in $(gh issue list --label "meeting:2026-12-07" --state all --json number --jq '.[].number'); do
  gh issue delete "$n" --yes && echo "deleted #$n"
done
gh issue reopen 16 >/dev/null 2>&1 || true
git fetch -q origin demo-start
git checkout -q main
git reset -q --hard origin/demo-start
git clean -fdq docs/
echo "Reset done. If you pushed demo changes, run: git push --force-with-lease origin main"
