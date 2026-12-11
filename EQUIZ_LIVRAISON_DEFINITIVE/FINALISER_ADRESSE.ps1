# Finalisation du domaine apres un deploiement teste, sans redeploiement.
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$project='791d620e-0570-4626-9d35-0f7bd4cd092d'
$environment='b20591db-99bd-4e0c-9c48-2e258d393ea9'
$backend='82495057-1b53-4db0-a858-af3594045546'
$frontend='c3490314-7ff9-4a97-a404-57149b189723'
$origin=Get-Location
try {
    $r=Get-Content -LiteralPath (Join-Path $root 'READY.json') -Raw | ConvertFrom-Json
    if (!$r.tested -or $r.patch -ne (Get-FileHash -LiteralPath (Join-Path $root 'MANIFEST.json')).Hash) { throw 'Installation testee introuvable.' }
    $log=Get-Content -LiteralPath (Join-Path $root 'DEPLOIEMENTS.txt')
    foreach ($item in @(@{label='backend';id=$backend},@{label='frontend';id=$frontend})) {
        $pattern='\s'+$item.label+'\s+NOUVEAU\s+([0-9a-fA-F-]{36})\s*$'
        $last=@($log | Where-Object {$_ -match $pattern}) | Select-Object -Last 1
        $match=[regex]::Match([string]$last,$pattern)
        if (!$match.Success) { throw 'Deploiement attendu introuvable.' }
        Set-Location (Join-Path $r.stage $item.label)
        $raw=railway.cmd deployment list --service $item.id --environment $environment --limit 10 --json
        if ($LASTEXITCODE -ne 0) { throw 'Lecture Railway impossible.' }
        $rows=(ConvertFrom-Json -InputObject ($raw -join "`n"))
        if (!$rows -or $rows[0].id -ne $match.Groups[1].Value -or $rows[0].status -ne 'SUCCESS') { throw 'Le deploiement attendu n est pas actif. Aucun changement de domaine.' }
    }
    $site='https://equiz-emines.up.railway.app'
    $api='https://backend-production-7e7e87c7.up.railway.app/api/health/'
    $cors=Invoke-WebRequest -Uri $api -Method Options -UseBasicParsing -TimeoutSec 25 -Headers @{Origin=$site;'Access-Control-Request-Method'='GET';'Access-Control-Request-Headers'='authorization'}
    if ([string]$cors.Headers['Access-Control-Allow-Origin'] -ne $site) { throw 'Origine CORS non confirmee. Aucun changement de domaine.' }
    Write-Host 'Domaine deja renomme ; verification HTTPS uniquement.' -ForegroundColor Cyan
    # The renamed domain is usable only after HTTPS responds; never open a guessed URL.
    $checked=$false; $until=(Get-Date).AddSeconds(90)
    while ((Get-Date) -lt $until) {
        try {
            $page=Invoke-WebRequest -Uri $site -UseBasicParsing -TimeoutSec 15
            if ($page.StatusCode -eq 200 -and $page.Content -match 'E-QUIZ') { $checked=$true; break }
        } catch { }
        Start-Sleep -Seconds 3
    }
    if (!$checked) { throw 'Domaine HTTP non confirme. Ne pas redeployer ; verifier le domaine Railway et le certificat.' }
    Set-Content -LiteralPath (Join-Path $PSScriptRoot 'SITE_URL.txt') -Value $site -Encoding ASCII
    Write-Host "Adresse validee : $site" -ForegroundColor Green
} catch { Write-Host $_.Exception.Message -ForegroundColor Red; exit 1 } finally { Set-Location $origin }
