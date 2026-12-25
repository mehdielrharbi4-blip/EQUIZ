# rag_healthcheck.ps1
# Diagnostic RAG : Ollama, modèles et génération test
param([string]$OllamaUrl = "http://127.0.0.1:11434")

Write-Host "=== État d'Ollama ===" -ForegroundColor Cyan
try {
    $response = Invoke-RestMethod -Uri "$OllamaUrl/api/tags" -Method Get -TimeoutSec 5
    Write-Host "  Ollama : OK" -ForegroundColor Green
    $models = $response.models | ForEach-Object { $_.name }
    Write-Host "  Modèles présents : $($models -join ', ')"
} catch {
    Write-Host "  Ollama : INJOIGNABLE ($OllamaUrl)" -ForegroundColor Red
    exit 1
}

Write-Host "`n=== Vérification des modèles requis ===" -ForegroundColor Cyan
$required = @("qwen3.5:4b", "qwen3-embedding:0.6b")
foreach ($model in $required) {
    if ($models -contains $model) {
        Write-Host "  $model : OK" -ForegroundColor Green
    } else {
        Write-Host "  $model : MANQUANT" -ForegroundColor Yellow
        Write-Host "    -> ollama pull $model"
    }
}

Write-Host "`n=== Test d'embedding ===" -ForegroundColor Cyan
try {
    $embed = Invoke-RestMethod -Uri "$OllamaUrl/api/embed" -Method Post -ContentType "application/json" -Body '{"model":"qwen3-embedding:0.6b","input":["test"]}' -TimeoutSec 30
    Write-Host "  Embedding : OK (vecteur de taille $($embed.embeddings[0].Count))" -ForegroundColor Green
} catch {
    Write-Host "  Embedding : ÉCHEC" -ForegroundColor Red
}

Write-Host "`n=== Test de génération ===" -ForegroundColor Cyan
try {
    $body = @{
        model = "qwen3.5:4b"
        stream = $false
        think = $false
        format = @{type="object";properties=@{answer=@{type="string"}};required=@("answer")}
        messages = @(@{role="user";content="Réponds 'OK' en JSON."})
        options = @{temperature=0.3;seed=42;num_ctx=512;num_predict=50}
    } | ConvertTo-Json -Depth 5
    $gen = Invoke-RestMethod -Uri "$OllamaUrl/api/chat" -Method Post -ContentType "application/json" -Body $body -TimeoutSec 60
    Write-Host "  Génération : OK" -ForegroundColor Green
    Write-Host "  Réponse : $($gen.message.content)"
} catch {
    Write-Host "  Génération : ÉCHEC" -ForegroundColor Red
}

Write-Host "`n=== Diagnostic terminé ===" -ForegroundColor Green
