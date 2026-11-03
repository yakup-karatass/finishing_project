param(
  [int]$RunSeconds = 20,
  [int]$Repeats = 3,
  [int]$RatePps = 5,
  [string[]]$Architectures = @('fuzzy', 'etx', 'geo'),
  [string[]]$MetricSets = @('M1', 'M2', 'M3', 'M4', 'M5')
)
$ErrorActionPreference = 'Stop'
$compose = Join-Path $PSScriptRoot 'docker-compose.yml'
$results = Join-Path (Split-Path $PSScriptRoot -Parent) 'data'
$env:DOCKER_CONFIG = Join-Path (Split-Path $PSScriptRoot -Parent) '.docker-cli'
New-Item -ItemType Directory -Force -Path $results | Out-Null
docker info --format '{{.ServerVersion}}'
if ($LASTEXITCODE -ne 0) { throw 'Docker engine is not available. Start Docker Desktop, then rerun this script.' }
foreach ($arch in $Architectures) {
  foreach ($metric in $MetricSets) {
    for ($rep = 1; $rep -le $Repeats; $rep++) {
      $runId = '{0}-{1}-{2}-{3}' -f $arch, $metric, $rep, (Get-Date -Format 'yyyyMMdd-HHmmss')
      $env:ARCH = $arch
      $env:METRICS = $metric
      $env:RATE_PPS = [string]$RatePps
      $env:RUN_SECONDS = [string]$RunSeconds
      $env:RUN_ID = $runId
      $project = ('manet-' + $runId).ToLower()
      Write-Host "Running $runId"
      try {
        docker compose --project-name $project -f $compose up --build -d
        if ($LASTEXITCODE -ne 0) { throw "Compose failed for $runId" }
        Start-Sleep -Seconds ($RunSeconds + 3)
        docker compose --project-name $project -f $compose logs --no-color | Set-Content -Encoding utf8 (Join-Path $results "$runId-console.log")
      }
      finally {
        docker compose --project-name $project -f $compose down
      }
    }
  }
}
Write-Host "Complete. Raw per-node measurements and console logs are in $results"
