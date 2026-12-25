# Uses the NVIDIA GPU when this machine has one, and changes nothing on a machine without one.
# Dot-source it before any docker compose command:   . "$PSScriptRoot\gpu.ps1"
#
# docker-compose.gpu.yml asks Docker for an NVIDIA GPU, so it would fail to start where there is none: it is added
# only when nvidia-smi answers. Then every docker compose command of the same window (build, up, exec) uses it:
# CUDA torch, bge-m3 and the reranker on the GPU (app/config.py device()). Ollama runs on the host and finds the GPU
# by itself either way.
#   $env:CAVT_GPU = "0"   before running: CPU even on a GPU machine (to compare)
#   $env:CAVT_GPU = "1"   GPU without asking nvidia-smi
function Test-NvidiaGpu {
    if ($env:CAVT_GPU -eq "0") { return $false }
    if ($env:CAVT_GPU -eq "1") { return $true }
    if (-not (Get-Command nvidia-smi -ErrorAction SilentlyContinue)) { return $false }
    & nvidia-smi -L *> $null
    return ($LASTEXITCODE -eq 0)
}

if (Test-NvidiaGpu) {
    $env:COMPOSE_FILE = "docker-compose.yml;docker-compose.gpu.yml"
    $card = (& nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>$null | Select-Object -First 1)
    Write-Host "GPU found ($card): the AI service runs on it (docker-compose.gpu.yml)." -ForegroundColor Green
} else {
    $env:COMPOSE_FILE = "docker-compose.yml"
    Write-Host "No NVIDIA GPU: everything runs on the CPU (docker-compose.yml)." -ForegroundColor Yellow
}
