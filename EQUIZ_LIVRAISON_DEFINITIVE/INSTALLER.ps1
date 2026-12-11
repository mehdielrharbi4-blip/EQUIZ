param([switch]$Deploy)
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$ready=Join-Path $root 'READY.json'
if(Test-Path $ready){Remove-Item -LiteralPath $ready -Force}
$manifestPath=Join-Path $root 'MANIFEST.json'
$m=Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
function Assert-Exit([string]$Message){if($LASTEXITCODE -ne 0){throw $Message}}
foreach($entry in $m.files){
    $file=Join-Path $root $entry.path
    if(!(Test-Path -LiteralPath $file -PathType Leaf) -or (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $entry.after_sha256){throw "Source invalide : $($entry.path)"}
}
$stage="$env:USERPROFILE\EQUIZ_FINITIONS_TESTEES_$(Get-Date -Format 'yyyyMMdd_HHmmssfff')"
$python="$env:USERPROFILE\EQUIZ_FAST_R42\.venv\Scripts\python.exe"
if(!(Test-Path -LiteralPath $python)){
    $venv=Join-Path $root '.venv-local'
    if(!(Test-Path "$venv\Scripts\python.exe")){ & py.exe -3.13 -m venv $venv; Assert-Exit 'Python 3.13 requis' }
    $python="$venv\Scripts\python.exe"
    & $python -m pip install -r "$root\backend\requirements-deploy.txt";Assert-Exit 'Installation Python en echec'
}
& $python -c "import sys, django, rest_framework, psycopg, pypdf, pypdfium2, httpx; assert sys.version_info[:2]==(3,13)";Assert-Exit 'Dependances Python manquantes'
$env:PYTHONUTF8='1';$env:PYTHONIOENCODING='utf-8'
$origin=Get-Location
try{
    Write-Host "`n=== 1. COPIE INDEPENDANTE ===" -ForegroundColor Cyan
    New-Item -ItemType Directory -Path $stage | Out-Null
    foreach($entry in $m.files){
        $file=Join-Path $stage $entry.path
        New-Item -ItemType Directory -Path (Split-Path -Parent $file) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $root $entry.path) -Destination $file -Force
    }
    Copy-Item -LiteralPath "$root\frontend\next-env.d.ts" -Destination "$stage\frontend\next-env.d.ts" -Force
    $cert="$env:USERPROFILE\EQUIZ_RAILWAY_20261211_044047\backend\certs\supabase-ca.crt"
    if(!(Test-Path -LiteralPath $cert)){
        $cert=Get-ChildItem -LiteralPath $env:USERPROFILE -Directory | Where-Object {$_.Name -like 'EQUIZ*'} | Sort-Object LastWriteTime -Descending | ForEach-Object { Join-Path $_.FullName 'backend\certs\supabase-ca.crt' } | Where-Object {Test-Path -LiteralPath $_ -PathType Leaf} | Select-Object -First 1
    }
    if(!$cert){$cert=(Read-Host 'Chemin du certificat CA officiel Supabase').Trim('"')}
    if(!(Test-Path -LiteralPath $cert -PathType Leaf)){throw 'Certificat absent. TLS ne sera pas desactive.'}
    New-Item -ItemType Directory -Path "$stage\backend\certs" -Force | Out-Null
    Copy-Item -LiteralPath $cert -Destination "$stage\backend\certs\supabase-ca.crt" -Force
    Set-Location $stage
    & $python -m unittest discover -s tests_r4 -v;Assert-Exit 'Tests moteur en echec'
    Write-Host "`n=== 2. INTEGRATION POSTGRESQL LOCALE ===" -ForegroundColor Cyan
    docker info --format '{{.ServerVersion}}';Assert-Exit 'Demarrer Docker Desktop'
    $container="equiz-final-test-$(Get-Date -Format 'yyyyMMddHHmmssfff')"
    docker run -d --rm --name $container -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=fast-local-test-only -e POSTGRES_DB=equiz_fast_test -p 127.0.0.1:55439:5432 pgvector/pgvector:pg17
    Assert-Exit 'Creation du PostgreSQL local impossible (port 55439)'
    try{
        $ok=$false
        for($i=0;$i -lt 30;$i++){docker exec $container pg_isready -h 127.0.0.1 -U postgres -d equiz_fast_test;if($LASTEXITCODE -eq 0){$ok=$true;break};Start-Sleep -Seconds 2}
        if(!$ok){throw 'Base de test locale non disponible'}
        Set-Location "$stage\backend"
        & $python manage.py shell --settings=config.settings_fast_pgtest -c "from django.conf import settings; assert settings.DATABASES['default']['HOST']=='127.0.0.1' and str(settings.DATABASES['default']['PORT'])=='55439'; from django.urls import resolve; print(resolve('/api/notifications/')); print('LOCAL_TEST_DB_OK')"
        Assert-Exit 'Isolation ou routes invalides'
        & $python manage.py test academics.test_r42_reserve academics.tests_quiz academics.tests_pdf_extraction academics.tests_modules academics.tests academics.tests_course_worker academics.test_final_release --settings=config.settings_fast_pgtest --noinput -v 2
        Assert-Exit 'Tests integration en echec. Aucun deploiement.'
    }finally{docker stop $container | Out-Null}
    Write-Host "`n=== 3. FRONTEND : TYPECHECK, TESTS, BUILD ===" -ForegroundColor Cyan
    Set-Location "$stage\frontend"
    npm.cmd ci --prefer-offline;Assert-Exit 'Installation npm en echec'
    $vars=@{NEXT_PUBLIC_SUPABASE_URL='https://example.invalid';NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY='test-build-only';NEXT_PUBLIC_API_URL='http://127.0.0.1:59999'}
    $old=@{}
    foreach($name in $vars.Keys){$old[$name]=[Environment]::GetEnvironmentVariable($name,'Process');[Environment]::SetEnvironmentVariable($name,$vars[$name],'Process')}
    try{
        npm.cmd run typecheck;Assert-Exit 'TypeScript en echec'
        npm.cmd test -- --runInBand --runTestsByPath 'src/lib/context/QuizWorkspace.test.tsx' 'src/lib/context/quiz-launch.test.ts' 'src/lib/context/FinalUx.test.tsx' 'src/lib/context/AdminPromotions.test.tsx' 'src/lib/context/AdminReportHistory.test.tsx' 'src/lib/context/NotificationBell.test.tsx' 'src/lib/context/LogoutForm.test.tsx' 'src/lib/context/AssignmentsPanel.test.tsx' 'src/lib/context/RecentDocuments.test.tsx' 'src/lib/context/WorkspaceLoading.test.tsx' 'src/lib/context/ScientificText.test.tsx' 'src/lib/context/QuizMathText.test.tsx' 'src/app/login/page.test.tsx';Assert-Exit 'Tests UX en echec. Aucun deploiement.'
        npm.cmd run build;Assert-Exit 'Compilation Next.js en echec'
    }finally{foreach($name in $vars.Keys){[Environment]::SetEnvironmentVariable($name,$old[$name],'Process')}}
    # Do not silently deploy untested source changes.
    foreach($entry in $m.files){if((Get-FileHash -LiteralPath (Join-Path $stage $entry.path) -Algorithm SHA256).Hash -ne $entry.after_sha256){throw "Source modifiee pendant les tests : $($entry.path)"}}
    @{stage=$stage;python=$python;tested=$true;patch=(Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash} | ConvertTo-Json | Set-Content -LiteralPath $ready -Encoding UTF8
    Write-Host "`n=== VERSION FINALE VALIDEE LOCALEMENT ===" -ForegroundColor Green
    Write-Host $stage
    if($Deploy){& powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$root\DEPLOYER.ps1";Assert-Exit 'Deploiement non confirme'}
    else{Write-Host "Executer DEPLOYER.ps1 apres autorisation des promotions."}
}finally{Set-Location $origin}
