# Put the repo back to the start of the demo so you can rehearse again (Windows PowerShell).
# Deletes issues created from the Dec 7 meeting and resets local files to the demo-start tag.
$ErrorActionPreference = "Stop"
$nums = gh issue list --label "meeting:2026-12-07" --state all --json number --jq ".[].number"
foreach ($n in $nums) { if ($n) { gh issue delete $n --yes; Write-Host "deleted #$n" } }
gh issue reopen 16 2>$null | Out-Null
git fetch --tags -q
git checkout -q main
git reset -q --hard demo-start
git clean -fdq docs/
Write-Host "Reset done. If you pushed demo changes, run: git push --force-with-lease origin main"
