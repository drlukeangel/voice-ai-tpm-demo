# Restore the baseline saved before the voice demo. No history rewriting.
# Demo usage: .\scripts\reset-demo.ps1 -DryRun previews the saved checkpoint;
# omit -DryRun to restore files/issues/project fields and push a normal commit.
# The Python helper owns validation and recovery, keeping one implementation
# shared by the voice workflow, this PowerShell entry point, and the tests.
param([switch]$DryRun)
$ErrorActionPreference = "Stop"
$helper = Join-Path $PSScriptRoot 'demo_state.py'
# Resolve from this script's location so callers need not be in scripts/.
if ($DryRun) { python $helper reset --dry-run }
else { python $helper reset }
# Propagate Python failures: never announce a successful reset after an API or
# push error. The helper keeps its checkpoint for inspection/retry on failure.
if ($LASTEXITCODE -ne 0) { throw 'Demo reset did not finish. Read the error above; the baseline is retained.' }
