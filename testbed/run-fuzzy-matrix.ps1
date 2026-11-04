param(
  [int]$RunSeconds = 20,
  [int]$Repeats = 3,
  [int]$RatePps = 5,
  [string[]]$Architectures = @('fuzzy_main','fuzzy_compact','fuzzy_geo'),
  [string[]]$MetricSets = @('M2','M3','M4','M5')
)
# Windows PowerShell can turn normal native-command stderr/progress output into
# terminating errors when this is Stop. We validate Docker exit codes explicitly.
$ErrorActionPreference = 'Continue'
$compose = Join-Path $PSScriptRoot 'docker-compose.yml'
$results = Join-Path (Split-Path $PSScriptRoot -Parent) 'data'
$env:DOCKER_CONFIG = Join-Path (Split-Path $PSScriptRoot -Parent) '.docker-cli'
$env:POLICY_MODE = 'fuzzy_only'
$runPrefix = if ($env:RUN_PREFIX) { $env:RUN_PREFIX } else { 'fuzzy' }
New-Item -ItemType Directory -Force -Path $results | Out-Null
docker info --format '{{.ServerVersion}}'
if ($LASTEXITCODE -ne 0) { throw 'Docker engine is not available. Start Docker Desktop, then rerun this script.' }
foreach ($arch in $Architectures) {
  foreach ($metric in $MetricSets) {
    for ($rep = 1; $rep -le $Repeats; $rep++) {
      $runId = '{0}-{1}-{2}-{3}-{4}' -f $runPrefix, $arch, $metric, $rep, (Get-Date -Format 'yyyyMMdd-HHmmss')
      $env:ARCH = $arch
      $env:METRICS = $metric
      $env:RATE_PPS = [string]$RatePps
      $env:RUN_SECONDS = [string]$RunSeconds
      $env:RUN_ID = $runId
      $project = ('manet-' + $runId).ToLower()
      $buildLog = Join-Path $results "$runId-compose.log"
      Write-Host "Running $runId"
      try {
        docker compose --project-name $project -f $compose up --build -d *> $buildLog
        if ($LASTEXITCODE -ne 0) { Get-Content $buildLog -Tail 40; throw "Compose failed for $runId; see $buildLog" }
        Start-Sleep -Seconds ($RunSeconds + 3)
        docker compose --project-name $project -f $compose logs --no-color | Set-Content -Encoding utf8 (Join-Path $results "$runId-console.log")
        if ($LASTEXITCODE -ne 0) { throw "Could not collect logs for $runId" }
      }
      finally {
        docker compose --project-name $project -f $compose down | Out-Null
      }
    }
  }
}
Write-Host "Complete. Raw fuzzy node measurements are in $results"
