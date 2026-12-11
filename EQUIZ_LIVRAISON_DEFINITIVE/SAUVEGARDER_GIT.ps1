# Save the clean release in a dedicated branch of an existing Git repository.
[CmdletBinding()]
param([string]$Archive = "$env:USERPROFILE\Downloads\EQUIZ_LIVRAISON_DEFINITIVE.zip", [string]$Repository = '')
$ErrorActionPreference='Stop'
function Git-Checked { & git.exe @args; if($LASTEXITCODE -ne 0){throw 'Commande Git en echec. Aucun push force. Consulter le message precedent.'} }
if(!(Test-Path -LiteralPath $Archive -PathType Leaf)){throw 'Archive originale introuvable. Utiliser -Archive avec son chemin.'}
if(!$Repository){$Repository=(Read-Host 'URL du repository Git existant (prive recommande)').Trim()}
# Accept normal HTTPS/SSH remotes, but never a URL embedding a token or password.
if($Repository -notmatch '^(https://[^/@\s]+/[^\s]+|git@[^:\s]+:[^\s]+|ssh://git@[^/\s]+/[^\s]+)$' -or $Repository -match '^https://[^/]*@|[?#]'){throw 'URL HTTPS ou SSH sans identifiant secret requise.'}
$stamp=Get-Date -Format 'yyyyMMdd_HHmmssfff'
$work=Join-Path $env:USERPROFILE "EQUIZ_GIT_BACKUP_$stamp"
$clean=Join-Path $work 'archive';$clone=Join-Path $work 'repository'
New-Item -ItemType Directory -Path $work | Out-Null
Expand-Archive -LiteralPath $Archive -DestinationPath $clean
# Validate the exact clean archive before staging; never copy runtime folders or secrets from the installation.
$indexPath=Join-Path $clean 'LIVRAISON_SHA256.json'
$index=Get-Content -LiteralPath $indexPath -Raw | ConvertFrom-Json
$files=@(Get-ChildItem -LiteralPath $clean -Recurse -File -Force)
if($files.Count -ne ($index.files.Count+1)){throw 'Contenu archive inattendu.'}
foreach($item in $index.files){
    if($item.path -match '(^|/)(\.git|node_modules|\.next|\.venv[^/]*|__pycache__|soutenance-logs)(/|$)|(^|/)\.env($|\.)|\.private($|\.)|\.pem$|\.key$|\.crt$|\.dump$|(^|/)(READY\.json|DEPLOIEMENTS\.txt|SITE_URL\.txt)$'){throw 'Fichier local ou prive inattendu.'}
    if([IO.Path]::IsPathRooted($item.path) -or $item.path -match '(^|/)\.\.(/|$)'){throw 'Chemin archive non valide.'}
    $path=Join-Path $clean $item.path
    if(!(Test-Path -LiteralPath $path -PathType Leaf) -or (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $item.sha256){throw 'Empreinte archive non valide.'}
}
Write-Host 'Archive propre verifiee. Aucun fichier de la base de production ni configuration privee ajoute.' -ForegroundColor Green
Git-Checked clone -- $Repository $clone
$branch="equiz-final-$stamp"
Git-Checked -C $clone switch -c $branch
$snapshot=Join-Path $clone 'EQUIZ_LIVRAISON_DEFINITIVE'
if(Test-Path -LiteralPath $snapshot){throw 'Le dossier existe deja dans le depot. Aucun ecrasement.'}
Move-Item -LiteralPath $clean -Destination $snapshot
# -f is limited to adding the verified snapshot (including next-env.d.ts); never used for pushing.
Git-Checked -C $clone add -f -- EQUIZ_LIVRAISON_DEFINITIVE
Git-Checked -C $clone status --short
Git-Checked -C $clone commit -m 'E-QUIZ - livraison definitive et rapport de soutenance'
Write-Host "Sauvegarde locale : $clone" -ForegroundColor Green
Write-Host "Branche : $branch"
if((Read-Host 'Saisir SAUVEGARDER pour pousser cette branche dans le repository existant') -ceq 'SAUVEGARDER'){
    Git-Checked -C $clone push -u origin $branch
    Write-Host "SAUVEGARDE GIT CONFIRMEE : $branch" -ForegroundColor Green
}else{Write-Host 'Commit local conserve. Aucun push effectue.' -ForegroundColor Yellow}
