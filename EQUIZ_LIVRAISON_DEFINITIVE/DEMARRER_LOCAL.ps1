param([string]$Certificate = '', [string]$EnvFile = '', [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$backend = Join-Path $root 'backend'
$venv = Join-Path $root '.venv-local'
$python = Join-Path $venv 'Scripts\python.exe'
$project = '791d620e-0570-4626-9d35-0f7bd4cd092d'
$environment = 'b20591db-99bd-4e0c-9c48-2e258d393ea9'
$service = '82495057-1b53-4db0-a858-af3594045546'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
function Assert-Exit([string]$Message) { if ($LASTEXITCODE -ne 0) { throw $Message } }
if (!(Test-Path -LiteralPath "$backend\worker_local.py")) { throw 'Extraire le ZIP complet avant de lancer ce script.' }
if (!(Test-Path -LiteralPath $python)) {
    Write-Host '=== INSTALLATION PYTHON LOCALE ===' -ForegroundColor Cyan
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        & py.exe -3.13 -m venv $venv
    } elseif (Get-Command python.exe -ErrorAction SilentlyContinue) {
        & python.exe -c "import sys; assert sys.version_info[:2] == (3,13)"
        Assert-Exit 'Python 3.13 requis.'
        & python.exe -m venv $venv
    } else { throw 'Installer Python 3.13 (python.org), puis relancer.' }
    Assert-Exit 'Creation du venv impossible.'
}
& $python -c "import sys; assert sys.version_info[:2] == (3,13)"
Assert-Exit 'Venv incompatible : Python 3.13 requis.'
$requirements = Join-Path $backend 'requirements-deploy.txt'
$marker = Join-Path $venv 'equiz-requirements.sha256'
$hash = ((Get-FileHash $requirements -Algorithm SHA256).Hash + ':' + (Get-FileHash "$backend\requirements.txt" -Algorithm SHA256).Hash)
if (!(Test-Path $marker) -or (Get-Content $marker -Raw).Trim() -ne $hash) {
    & $python -m pip install -r $requirements
    Assert-Exit 'Installation des dependances Python en echec.'
    & $python -m pip check
    Assert-Exit 'Dependances Python incoherentes.'
    Set-Content -LiteralPath $marker -Value $hash -Encoding ASCII
}
if (!(Get-Command railway.cmd -ErrorAction SilentlyContinue)) {
    if (!(Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw 'Installer Node.js (avec npm) pour obtenir Railway CLI.' }
    npm.cmd install -g @railway/cli
    Assert-Exit 'Installation Railway CLI en echec.'
    $prefix = (npm.cmd prefix -g | Out-String).Trim()
    if ($prefix) { $env:Path = "$prefix;$env:Path" }
}
if (!(Get-Command railway.cmd -ErrorAction SilentlyContinue)) { throw 'Railway CLI introuvable : rouvrir PowerShell.' }
railway.cmd whoami
if ($LASTEXITCODE -ne 0) {
    railway.cmd login
    Assert-Exit 'Authentification Railway impossible.'
}
$ca = Join-Path $backend 'certs\supabase-ca.crt'
if ($Certificate) {
    if (!(Test-Path -LiteralPath $Certificate -PathType Leaf)) { throw 'Certificat indique introuvable.' }
} elseif (!(Test-Path -LiteralPath $ca)) {
    $candidates = Get-ChildItem -LiteralPath $env:USERPROFILE -Directory | Where-Object { $_.Name -match '^EQUIZ_(UX_FINAL_DEPLOY_|RETOUCHES_DEPLOY_|FINAL_DEPLOY_|RAILWAY_)' } | Sort-Object LastWriteTime -Descending
    foreach ($candidate in $candidates) {
        $p = Join-Path $candidate.FullName 'backend\certs\supabase-ca.crt'
        if (Test-Path -LiteralPath $p -PathType Leaf) { $Certificate = $p; break }
    }
    if (!$Certificate) { $Certificate = (Read-Host 'Chemin du certificat CA Supabase officiel (supabase-ca.crt)').Trim('"') }
}
if ($Certificate) {
    if (!(Test-Path -LiteralPath $Certificate -PathType Leaf)) { throw 'Certificat CA introuvable. Ne jamais desactiver TLS.' }
    New-Item -ItemType Directory -Path (Split-Path -Parent $ca) -Force | Out-Null
    if ((Resolve-Path -LiteralPath $Certificate).Path -ne $ca) { Copy-Item -LiteralPath $Certificate -Destination $ca -Force }
}
if (!(Test-Path -LiteralPath $ca -PathType Leaf)) { throw 'Certificat CA absent.' }
if (!$EnvFile) {
    $known = "$env:USERPROFILE\OneDrive\Documents\ChatGPT\Projet info\EQUIZ_FAST\.env.freellmapi.private"
    if (Test-Path -LiteralPath $known -PathType Leaf) { $EnvFile = $known }
}
if ($EnvFile -and !(Test-Path -LiteralPath $EnvFile -PathType Leaf)) { throw 'Fichier prive FreeLLMAPI introuvable.' }
if ($EnvFile) { $EnvFile = (Resolve-Path -LiteralPath $EnvFile).Path }
Write-Host 'Ouvrir FreeLLMAPI Desktop, API locale 127.0.0.1:31415. Verifier les routes gratuites autorisees et le droit de transmettre les cours.' -ForegroundColor Cyan
if (!$CheckOnly) {
    Write-Host 'Arreter le worker local precedent (Ctrl+C), et verifier que le worker Railway est arrete. Ne pas arreter frontend/backend.' -ForegroundColor Yellow
}
$confirm = Read-Host 'Saisir OUI si FreeLLMAPI est pret, routes autorisees, et (hors mode controle) anciens workers arretes'
if ($confirm -ne 'OUI') { throw 'Demarrage annule. Aucun changement de production.' }
$cliArgs = @('run','--project',$project,'--environment',$environment,'--service',$service,'--no-local',$python,'-u',(Join-Path $backend 'worker_local.py'))
if ($EnvFile) { $cliArgs += @('--env-file',$EnvFile) }
if ($CheckOnly) { $cliArgs += '--check' }
Push-Location $backend
try {
    & railway.cmd @cliArgs
    Assert-Exit 'Worker en echec. Lire la categorie sans transmettre de secret.'
} finally { Pop-Location }
