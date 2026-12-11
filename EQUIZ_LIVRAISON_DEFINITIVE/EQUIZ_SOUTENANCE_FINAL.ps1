# E-QUIZ : demarrage de soutenance Windows 5.1+, sans installation ni deploiement.
[CmdletBinding()]
param([string]$Installation = '', [string]$FichierPrive = '', [switch]$TesterIA)
$ErrorActionPreference = 'Stop'
$site = 'https://equiz-emines.up.railway.app'
$api = 'https://backend-production-7e7e87c7.up.railway.app/api/health/'
$project = '791d620e-0570-4626-9d35-0f7bd4cd092d'
$environment = 'b20591db-99bd-4e0c-9c48-2e258d393ea9'
$backend = '82495057-1b53-4db0-a858-af3594045546'
$frontend = 'c3490314-7ff9-4a97-a404-57149b189723'
$versionHash = '5B6104A39EE603C376E32BA29925B1A4CF5F7D207F607FED31F798C0DC185317'
$origin = Get-Location
function Assert-Exit([string]$message) { if ($LASTEXITCODE -ne 0) { throw $message } }
function Section([string]$title) { Write-Host "`n=== $title ===" -ForegroundColor Cyan }
function Check-Web {
    $health = Invoke-RestMethod -Uri $api -TimeoutSec 25
    if ($health.status -ne 'ok') { throw 'Backend : reponse de sante inattendue.' }
    $page = Invoke-WebRequest -Uri $site -UseBasicParsing -TimeoutSec 25
    if ($page.StatusCode -ne 200 -or $page.Content -notmatch 'E-QUIZ') { throw 'Frontend : HTTP ou application inattendue.' }
    $cors=Invoke-WebRequest -Uri $api -Method Options -UseBasicParsing -TimeoutSec 25 -Headers @{Origin=$site;'Access-Control-Request-Method'='GET';'Access-Control-Request-Headers'='authorization'}
    if ([string]$cors.Headers['Access-Control-Allow-Origin'] -ne $site) { throw 'Origine CORS non autorisee.' }
    Write-Host 'BACKEND OK / FRONTEND HTTP 200' -ForegroundColor Green
}
function Get-Workers {
    # Exclude read-only checks. Never display command lines or kill processes.
    $matches = @(Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'python3.exe'" | Where-Object {
        $_.CommandLine -and (($_.CommandLine -match '(?i)worker_local\.py') -or ($_.CommandLine -match '(?i)manage\.py.*analyser_cours.*--watch')) -and $_.CommandLine -notmatch '(?i)(?:^|\s)--check(?:\s|$)'
    })
    # Windows venv may create a parent Python launcher and a child Python process.
    @($matches | Where-Object { $candidate = $_; -not ($matches | Where-Object { $_.ParentProcessId -eq $candidate.ProcessId }) })
}
function Test-LocalPort {
    $client = New-Object System.Net.Sockets.TcpClient
    try { $ar=$client.BeginConnect('127.0.0.1',31415,$null,$null); if (!$ar.AsyncWaitHandle.WaitOne(1000)) { return $false }; $client.EndConnect($ar); return $true }
    catch { return $false } finally { $client.Close() }
}
function Quote-PS([string]$value) { "'" + $value.Replace("'", "''") + "'" }
try {
    Section '1. VERSION FINALE INSTALLEE ET TESTEE'
    if (!$Installation -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'READY.json'))) { $Installation=$PSScriptRoot }
    if (!$Installation) {
        $Installation = Get-ChildItem -LiteralPath $env:USERPROFILE -Directory | Where-Object { $_.Name -like 'EQUIZ_DEFINITIF_*' -and (Test-Path -LiteralPath (Join-Path $_.FullName 'READY.json')) -and (Test-Path -LiteralPath (Join-Path $_.FullName 'MANIFEST.json')) } | Sort-Object LastWriteTime -Descending | ForEach-Object { if ((Get-FileHash -LiteralPath (Join-Path $_.FullName 'MANIFEST.json')).Hash -eq $versionHash) { $_.FullName } } | Select-Object -First 1
    }
    if (!$Installation) { throw 'Installation finale introuvable. Terminer INSTALLER.ps1 -Deploy de EQUIZ_LIVRAISON_DEFINITIVE.zip. Ou indiquer -Installation.' }
    $Installation = (Resolve-Path -LiteralPath $Installation).Path
    $manifestPath = Join-Path $Installation 'MANIFEST.json'
    $ready = Get-Content -LiteralPath (Join-Path $Installation 'READY.json') -Raw | ConvertFrom-Json
    if (!$ready.tested -or $ready.patch -ne $versionHash -or (Get-FileHash -LiteralPath $manifestPath).Hash -ne $versionHash) { throw 'La version selectionnee ne correspond pas aux finitions finales testees.' }
    $urlFile=Join-Path $Installation 'SITE_URL.txt'
    if (!(Test-Path -LiteralPath $urlFile -PathType Leaf)) { throw 'Adresse de production non confirmee. Terminer le deploiement et le controle du domaine.' }
    $site=(Get-Content -LiteralPath $urlFile -Raw).Trim()
    if ($site -ne 'https://equiz-emines.up.railway.app') { throw 'Adresse inattendue dans SITE_URL.txt.' }
    $stage = [string]$ready.stage; $python = [string]$ready.python
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    foreach ($entry in $manifest.files) {
        $file = Join-Path $stage $entry.path
        if (!(Test-Path -LiteralPath $file -PathType Leaf) -or (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $entry.after_sha256) { throw "Fichier absent ou modifie : $($entry.path)" }
    }
    $launcher = Join-Path $stage 'backend\worker_local.py'
    if (!(Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Python de la version testee introuvable.' }
    if (!$FichierPrive) { $FichierPrive = "$env:USERPROFILE\OneDrive\Documents\ChatGPT\Projet info\EQUIZ_FAST\.env.freellmapi.private" }
    if (!(Test-Path -LiteralPath $FichierPrive -PathType Leaf)) { throw 'Fichier local FreeLLMAPI introuvable. Utiliser -FichierPrive. Ne pas partager la cle.' }
    $FichierPrive = (Resolve-Path -LiteralPath $FichierPrive).Path
    $rail = (Get-Command railway.cmd -ErrorAction Stop).Source
    Write-Host 'Empreintes et installation OK.' -ForegroundColor Green
    Section '2. RAILWAY : VERSION ET HTTP'
    # The deployment script records the exact new IDs after each submission.
    $deploymentLog = Get-Content -LiteralPath (Join-Path $Installation 'DEPLOIEMENTS.txt')
    foreach ($item in @(@{label='backend';id=$backend},@{label='frontend';id=$frontend})) {
        $label=$item.label; $sid=$item.id
        $pattern = '\s'+$label+'\s+NOUVEAU\s+([0-9a-fA-F-]{36})\s*$'
        $last = @($deploymentLog | Where-Object { $_ -match $pattern }) | Select-Object -Last 1
        $match = [regex]::Match([string]$last,$pattern)
        if (!$match.Success) { throw "Deploiement final non enregistre : $label. Ne pas redeployer automatiquement." }
        $expected = $match.Groups[1].Value
        Set-Location (Join-Path $stage $label)
        $raw = & $rail deployment list --service $sid --environment $environment --limit 10 --json
        Assert-Exit "Railway CLI : lecture impossible ($label). Verifier railway login."
        $rows = (ConvertFrom-Json -InputObject ($raw -join "`n"))
        if (!$rows -or $rows[0].id -ne $expected -or $rows[0].status -ne 'SUCCESS') { throw "Deploiement attendu non confirme ($label). Consulter Railway ; aucune mise en production automatique." }
        Write-Host "$label : SUCCESS ($expected)" -ForegroundColor Green
    }
    Check-Web
    Section '3. FREELLMAPI DESKTOP' 
    if (!(Test-LocalPort)) {
        # Open only an installed matching Start-menu app if identifiable.
        $app = Get-StartApps -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '(?i)free\s*llm\s*api' } | Select-Object -First 1
        if ($app) { Start-Process explorer.exe -ArgumentList ("shell:AppsFolder\" + $app.AppID) }
        else { Write-Host 'Ouvrir FreeLLMAPI Desktop manuellement (application non identifiee dans le menu Demarrer).' -ForegroundColor Yellow }
        $until=(Get-Date).AddSeconds(60)
        while (!(Test-LocalPort) -and (Get-Date) -lt $until) { Start-Sleep -Seconds 2 }
    }
    if (!(Test-LocalPort)) { throw 'FreeLLMAPI Desktop ne repond pas sur 127.0.0.1:31415.' }
    Section '4. SUPABASE, CONFIGURATION GROQ ET CATALOGUE LOCAL'
    Set-Location (Join-Path $stage 'backend')
    $run = @('run','--project',$project,'--environment',$environment,'--service',$backend,'--no-local')
    & $rail @run $python manage.py final_preflight --settings=config.settings_railway
    Assert-Exit 'Permissions ou migrations de production non confirmees.'
    & $rail @run $python -u $launcher --env-file $FichierPrive --check
    Assert-Exit 'Preflight du worker en echec (base, TLS, cle, catalogue ou configuration).'
    & $rail @run $python manage.py fast_status --settings=config.settings_railway
    Assert-Exit 'Lecture du reservoir impossible.'
    if ($TesterIA) {
        Section '5. TEST REEL DES DEUX API (SANS DOCUMENT NI ECRITURE)'
        Write-Host 'Verifier dans FreeLLMAPI Desktop que le routage auto est reserve aux fournisseurs gratuits.' -ForegroundColor Yellow
        if ((Read-Host 'Saisir OUI pour autoriser un appel synthetique Groq et un appel FreeLLMAPI') -cne 'OUI') { throw 'Test IA non autorise. Relancer sans -TesterIA pour les controles de disponibilite seulement.' }
        $probe = Join-Path ([System.IO.Path]::GetTempPath()) ('equiz_probe_'+[guid]::NewGuid().ToString('N')+'.py')
        try {
@'
import sys, os, json
from pathlib import Path
import httpx
try:
    sys.path.insert(0, str(Path(sys.argv[1])))
    sys.path.insert(0, str(Path(sys.argv[1]) / 'equiz_logic_api'))
    from fast_probe import read_env_file
    from simple_quiz import execute
    key = read_env_file(sys.argv[2]).get('EQUIZ_FREELLMAPI_KEY','')
    if not key: raise ValueError('missing_key')
    os.environ.update(EQUIZ_FREELLMAPI_KEY=key,EQUIZ_FREE_ONLY_FREELLMAPI='1',EQUIZ_LOGIC_API_ALLOW_COURSE='1',EQUIZ_FAST_GATEWAY_URL='http://127.0.0.1:31415/v1')
    os.environ.pop('EQUIZ_FAST_TAILSCALE_HOST',None)
    body={'kb':{'documents':[{'doc_id':'test','items':[{'item_id':'test-1','page':1,'texte_source':'Un triangle a exactement trois cotes.'}]}]},'difficulty':'easy','format':'single','count':1,'seed':42,'module_title':'Test technique','orientation':'knowledge'}
    result=execute(body)
    if result.get('status')!='ok' or len(result.get('questions',[]))!=1:
        print('FREELLMAPI_INFERENCE_FAILED'); sys.exit(1)
    print('FREELLMAPI_INFERENCE_OK (one structurally valid synthetic QCM)')
    from academics.rag_provider import MODEL, URL, KEY_ENV
    with httpx.Client(timeout=35,trust_env=False,follow_redirects=False) as client:
        r=client.post(URL,headers={'Authorization':'Bearer '+os.environ[KEY_ENV]},json={'model':MODEL,'messages':[{'role':'user','content':'Return only a JSON object with the integer 4 under key result. Compute 2+2.'}],'response_format':{'type':'json_object'},'max_completion_tokens':1024})
        r.raise_for_status()
        content=r.json()['choices'][0]['message']['content']
        if json.loads(content).get('result')!=4: raise ValueError('unexpected_result')
    print('GROQ_INFERENCE_OK (synthetic request)')
except Exception as exc:
    print('IA_PROBE_FAILED: '+type(exc).__name__); sys.exit(1)
'@ | Set-Content -LiteralPath $probe -Encoding UTF8
            & $rail @run $python -u $probe (Join-Path $stage 'backend') $FichierPrive
            Assert-Exit 'Test IA reel non concluant : quota, reseau ou sortie invalide. Aucun redemarrage automatique.'
        } finally { if (Test-Path -LiteralPath $probe) { Remove-Item -LiteralPath $probe -Force } }
    } else { Write-Host 'Inference reelle non testee. Option -TesterIA disponible.' -ForegroundColor Yellow }
    Section '6. WORKER LOCAL'
    $workers = @(Get-Workers)
    if ($workers.Count -gt 1) { throw 'Plusieurs workers potentiels detectes. Arreter les anciens manuellement (Ctrl+C).' }
    if ($workers.Count -eq 1) {
        if ($workers[0].CommandLine.IndexOf($launcher,[StringComparison]::OrdinalIgnoreCase) -lt 0) { throw 'Worker d une autre version detecte. Arreter son terminal avec Ctrl+C puis relancer.' }
        Write-Host "Worker final deja present (PID $($workers[0].ProcessId)). Pas de doublon. Verifier son journal : WORKER_SESSION_READY / WORKER_IDLE." -ForegroundColor Yellow
        Write-Host 'Processus present et preflight OK ; son activite effective n est pas prouvee par ce controle.'
    } else {
        $logs = Join-Path $Installation 'soutenance-logs'
        New-Item -ItemType Directory -Path $logs -Force | Out-Null
        $stamp=Get-Date -Format 'yyyyMMdd_HHmmssfff'
        $out=Join-Path $logs "worker-$stamp.out.log"; $err=Join-Path $logs "worker-$stamp.err.log"
        $arguments=@($run)+@($python,'-u',$launcher,'--env-file',$FichierPrive)
        $command = '$ErrorActionPreference=''Stop''; Set-Location -LiteralPath '+(Quote-PS (Join-Path $stage 'backend'))+'; & '+(Quote-PS $rail)+' '+(($arguments | ForEach-Object {Quote-PS ([string]$_)}) -join ' ')+'; exit $LASTEXITCODE'
        $encoded=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
        $proc=Start-Process powershell.exe -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-EncodedCommand',$encoded) -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
        $deadline=(Get-Date).AddSeconds(90); $session=$false
        while ((Get-Date) -lt $deadline) {
            $proc.Refresh(); if ($proc.HasExited) { throw "Worker arrete. Consulter les journaux locaux dans $logs." }
            if ((Test-Path -LiteralPath $out) -and (Select-String -LiteralPath $out -Pattern 'WORKER_SESSION_READY' -Quiet)) { $session=$true; break }
            Start-Sleep -Seconds 2
        }
        if (!$session) { throw "Demarrage non confirme. Le processus peut encore etre actif. Consulter $logs ; ne pas lancer de doublon." }
        if (@(Get-Workers).Count -ne 1) { throw 'Nombre de workers inattendu apres demarrage.' }
        Write-Host 'WORKER_SESSION_READY : session de traitement acquise.' -ForegroundColor Green
        Write-Host "Journaux prives : $logs"
    }
    Section '7. OUVERTURE DU SITE'
    Check-Web
    Start-Process $site
    Write-Host "E-QUIZ : $site" -ForegroundColor Green
    Write-Host 'Garder le PC eveille, Internet et FreeLLMAPI Desktop actifs. Tester un vrai quiz avant la presentation.'
} catch {
    Write-Host ("CONTROLE NON VALIDE : " + $_.Exception.Message) -ForegroundColor Red
    exit 1
} finally { Set-Location $origin }
