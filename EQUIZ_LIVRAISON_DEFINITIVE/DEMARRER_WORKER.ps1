$ErrorActionPreference='Stop'
$r=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'READY.json') -Raw | ConvertFrom-Json
if (!$r.tested) { throw 'Installation non validee.' }
$m=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'MANIFEST.json') -Raw | ConvertFrom-Json
if ($r.patch -ne (Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'MANIFEST.json')).Hash) { throw 'Version non validee.' }
$stage=$r.stage; $python=$r.python
$private="$env:USERPROFILE\OneDrive\Documents\ChatGPT\Projet info\EQUIZ_FAST\.env.freellmapi.private"
if (!(Test-Path -LiteralPath $private)) { throw 'Configuration FreeLLMAPI locale introuvable.' }
if ((Read-Host 'Saisir OUI si ancien worker arrete, nouveau site deploye et FreeLLMAPI Desktop ouvert') -cne 'OUI') { throw 'Annule.' }
$launcher=Join-Path $stage 'backend\worker_local.py'
if (!(Test-Path -LiteralPath $launcher)) { throw 'Worker final introuvable.' }
Set-Location "$stage\backend"
railway.cmd run --project '791d620e-0570-4626-9d35-0f7bd4cd092d' --environment 'b20591db-99bd-4e0c-9c48-2e258d393ea9' --service '82495057-1b53-4db0-a858-af3594045546' --no-local $python -u $launcher --env-file $private
if ($LASTEXITCODE -ne 0) { throw 'Worker en echec.' }
