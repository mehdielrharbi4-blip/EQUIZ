param([Parameter(Mandatory=$true)][string]$Benchmark,[Parameter(Mandatory=$true)][string]$EnvFile,[Parameter(Mandatory=$true)][string]$Output,[string]$Python="python",[switch]$ConfirmFreeRoutes)
$ErrorActionPreference='Stop'
if (!$ConfirmFreeRoutes) { throw 'Confirm first that the active FreeLLMAPI chain is free and authorized for course data.' }
if (!(Test-Path -LiteralPath $Benchmark) -or !(Test-Path -LiteralPath $EnvFile)) { throw 'Missing private local input.' }
& $Python "$PSScriptRoot\backend\equiz_logic_api\simple_trial.py" --benchmark $Benchmark --env-file $EnvFile --output $Output --confirm-free-routes --count 10
if ($LASTEXITCODE -ne 0) { throw 'Local test failed.' }
