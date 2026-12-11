param([switch]$Full)
$ErrorActionPreference='Stop'
$readyFile=Join-Path $PSScriptRoot 'READY.json'
if (!(Test-Path -LiteralPath $readyFile)) { throw 'Executer INSTALLER.ps1 et valider les tests reponse unique avant le deploiement.' }
$r=Get-Content -LiteralPath $readyFile -Raw | ConvertFrom-Json
$m=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'MANIFEST.json') -Raw | ConvertFrom-Json
if (!$r.tested -or $r.patch -ne (Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'MANIFEST.json')).Hash) { throw 'Preparation non validee.' }
$stage=$r.stage; $python=$r.python
foreach ($entry in $m.files) { if ((Get-FileHash -LiteralPath (Join-Path $stage $entry.path) -Algorithm SHA256).Hash -ne $entry.after_sha256) { throw "Fichier modifie apres test : $($entry.path)" } }
$project='791d620e-0570-4626-9d35-0f7bd4cd092d'
$environment='b20591db-99bd-4e0c-9c48-2e258d393ea9'
$backend='82495057-1b53-4db0-a858-af3594045546'
$frontend='c3490314-7ff9-4a97-a404-57149b189723'
$origin=Get-Location
try {
    Set-Location "$stage\backend"
    Write-Host "`n=== CONTROLE DE LA CONFIGURATION EXISTANTE ===" -ForegroundColor Cyan
    railway.cmd run --project $project --environment $environment --service $backend --no-local $python manage.py check --settings=config.settings_railway
    if ($LASTEXITCODE -ne 0) { throw 'Configuration Django invalide.' }
    railway.cmd run --project $project --environment $environment --service $backend --no-local $python manage.py final_preflight --settings=config.settings_railway
    if ($LASTEXITCODE -ne 0) { throw 'Preflight production en echec. Si permissions promotions absentes, executer AUTORISER_PROMOTIONS.sql dans Supabase, puis relancer DEPLOYER.ps1.' }
    Write-Host 'Verifier le credit Railway. Par defaut seul le frontend est mis a jour ; le backend est conserve.'
    if ((Read-Host 'Saisir DEPLOYER si les credits sont suffisants') -cne 'DEPLOYER') { throw 'Deploiement annule.' }
    function Deploy-Service([string]$service,[string]$folder,[string]$label) {
        Set-Location $folder
        railway.cmd link --project $project --environment $environment --service $service --json | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Lien Railway impossible : $label" }
        $beforeRaw=railway.cmd deployment list --service $service --environment $environment --limit 1 --json
        if ($LASTEXITCODE -ne 0) { throw "Lecture deploiement impossible : $label" }
        $before=(ConvertFrom-Json -InputObject ($beforeRaw -join "`n"))
        if (!$before -or !$before[0].id) { throw "Deploiement precedent introuvable : $label" }
        Write-Host "Version precedente $label : $($before[0].id)"
        Add-Content -LiteralPath (Join-Path $PSScriptRoot "DEPLOIEMENTS.txt") -Encoding UTF8 -Value "$(Get-Date -Format o) $label PRECEDENT $($before[0].id)"
        $output=railway.cmd up . --path-as-root --project $project --environment $environment --service $service --message "EQUIZ - harmonisation finale $label" --detach
        $exit=$LASTEXITCODE
        $output | Write-Host
        if ($exit -ne 0) { throw "Soumission en echec : $label" }
        $match=[regex]::Match(($output -join "`n"),'[?&]id=([0-9a-fA-F-]{36})')
        if (!$match.Success) { throw "Soumission effectuee mais ID non lu pour $label. Verifier Railway sans relancer." }
        $id=$match.Groups[1].Value
        if ($id -eq $before[0].id) { throw 'Identifiant du nouveau deploiement inattendu.' }
        Write-Host "Deploiement soumis : $id"
        Add-Content -LiteralPath (Join-Path $PSScriptRoot "DEPLOIEMENTS.txt") -Encoding UTF8 -Value "$(Get-Date -Format o) $label NOUVEAU $id"
        $until=(Get-Date).AddMinutes(15)
        $last=''
        while ((Get-Date) -lt $until) {
            $raw=railway.cmd deployment list --service $service --environment $environment --limit 10 --json
            if ($LASTEXITCODE -eq 0) {
                $rows=ConvertFrom-Json -InputObject ($raw -join "`n")
                $row=@($rows) | Where-Object { $_.id -eq $id } | Select-Object -First 1
                if ($row) {
                    if ($last -ne $row.status) { Write-Host "$label : $($row.status)"; $last=$row.status }
                    if ($row.status -eq 'SUCCESS') { return }
                    if ($row.status -in @('FAILED','CRASHED','REMOVED','SKIPPED','NEEDS_APPROVAL')) { throw "$label : $($row.status). Ne pas relancer aveuglement." }
                }
            }
            Start-Sleep -Seconds 5
        }
        throw "Statut final non confirme : $label ($id). Verifier Railway avant toute relance."
    }
    Write-Host "`n=== BACKEND ===" -ForegroundColor Cyan
    if ($Full) {
        Deploy-Service $backend "$stage\backend" 'backend'
    } else {
        $expectedBackend='d279048e-1d01-4037-8780-ecfb1236afe9'
        Set-Location "$stage\backend"
        railway.cmd link --project $project --environment $environment --service $backend --json | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Lien backend impossible.' }
        $raw=railway.cmd deployment list --service $backend --environment $environment --limit 10 --json
        if ($LASTEXITCODE -ne 0) { throw 'Lecture backend impossible.' }
        $rows=ConvertFrom-Json -InputObject ($raw -join "`n")
        if (!$rows -or $rows[0].id -ne $expectedBackend -or $rows[0].status -ne 'SUCCESS') { throw 'Backend de reference non confirme. Ne pas redeployer sans verifier la version active.' }
        Add-Content -LiteralPath (Join-Path $PSScriptRoot 'DEPLOIEMENTS.txt') -Encoding UTF8 -Value "$(Get-Date -Format o) backend NOUVEAU $expectedBackend"
        Write-Host 'Backend de reference conserve (SUCCESS).' -ForegroundColor Green
    }
    $health=Invoke-RestMethod -Uri 'https://backend-production-7e7e87c7.up.railway.app/api/health/' -TimeoutSec 30
    if ($health.status -ne 'ok') { throw 'Backend HTTP non valide.' }
    Write-Host "`n=== FRONTEND ===" -ForegroundColor Cyan
    Deploy-Service $frontend "$stage\frontend" 'frontend'
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$PSScriptRoot\FINALISER_ADRESSE.ps1"
    if ($LASTEXITCODE -ne 0) { throw 'Deploiements effectues ; adresse non validee. Relancer uniquement FINALISER_ADRESSE.ps1.' }
    $site=(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'SITE_URL.txt') -Raw).Trim()
    Write-Host "`n=== DEPLOIEMENT CONFIRME ===" -ForegroundColor Green
    Write-Host $site
    Start-Process $site
    Write-Host "Demarrer le nouveau worker avec DEMARRER_WORKER.ps1. Ne pas redemarrer l ancien."
} finally { Set-Location $origin }
