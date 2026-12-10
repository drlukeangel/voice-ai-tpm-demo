# Restore the baseline saved before the voice demo. No history rewriting.
param([switch]$DryRun)
$ErrorActionPreference = "Stop"
$helper = Join-Path $PSScriptRoot 'demo_state.py'
if ($DryRun) { python $helper reset --dry-run }
else { python $helper reset }
if ($LASTEXITCODE -ne 0) { throw 'Demo reset did not finish. Read the error above; the baseline is retained.' }
