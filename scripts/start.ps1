# Starts CAVT on any machine: on the GPU when there is an NVIDIA one, else on the CPU (scripts\gpu.ps1).
# Run from anywhere:   powershell -ExecutionPolicy Bypass -File scripts\start.ps1          (start)
#                      powershell -ExecutionPolicy Bypass -File scripts\start.ps1 -Build   (rebuild first)
param([switch]$Build)
Set-Location (Join-Path $PSScriptRoot "..")
. "$PSScriptRoot\gpu.ps1"
$up = @("compose", "up", "-d")
if ($Build) { $up += "--build" }
& docker @up
if ($LASTEXITCODE -ne 0 -and $env:COMPOSE_FILE -like "*gpu*") {
    # nvidia-smi answers but Docker cannot hand the GPU to a container (old driver, no WSL 2 GPU support):
    # the system still starts, on the CPU
    Write-Host "Docker could not use the GPU: starting on the CPU instead." -ForegroundColor Yellow
    $env:COMPOSE_FILE = "docker-compose.yml"
    & docker compose up -d --build
}
Write-Host "UI: http://localhost:8081   (wait about a minute for the AI service to load its models)" -ForegroundColor Cyan
