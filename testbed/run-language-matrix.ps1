param(
  [ValidateSet('all','nodejs','python','cpp')][string]$Language='all',
  [int]$RunSeconds=20,
  [int]$Repeats=3
)
$ErrorActionPreference='Continue'
$compose=Join-Path $PSScriptRoot 'docker-compose-crosslang.yml'
$results=Join-Path (Split-Path $PSScriptRoot -Parent) 'data'
$env:DOCKER_CONFIG=Join-Path (Split-Path $PSScriptRoot -Parent) '.docker-cli'
New-Item -ItemType Directory -Force -Path $results | Out-Null
docker info --format '{{.ServerVersion}}'
if($LASTEXITCODE -ne 0){throw 'Docker engine unavailable'}
$languages=if($Language -eq 'all'){@('nodejs','python','cpp')}else{@($Language)}
$targets=@{nodejs='node-run';python='python-run';cpp='cpp-run'}
foreach($lang in $languages){
  $env:LANGUAGE=$lang;$env:TARGET=$targets[$lang]
  for($rep=1;$rep -le $Repeats;$rep++){
    $runId='lang-{0}-M2-{1}-{2}' -f $lang,$rep,(Get-Date -Format 'yyyyMMdd-HHmmss')
    $env:RUN_SECONDS=[string]$RunSeconds;$env:RUN_ID=$runId
    $project=('manet-'+$runId).ToLower();$composeLog=Join-Path $results "$runId-compose.log"
    Write-Host "Running $runId"
    try{
      docker compose --project-name $project -f $compose up --build -d *> $composeLog
      if($LASTEXITCODE -ne 0){Get-Content $composeLog -Tail 50;throw "Compose failed: $runId"}
      $deadline=(Get-Date).AddSeconds($RunSeconds+45);$complete=0
      do{
        Start-Sleep -Seconds 1;$complete=0
        for($node=1;$node -le 5;$node++){
          $nodeLog=Join-Path $results "$runId-node-$node.jsonl"
          if((Test-Path $nodeLog) -and (Select-String -Path $nodeLog -Pattern '"type":"summary"' -Quiet)){$complete++}
        }
      }while($complete -lt 5 -and (Get-Date) -lt $deadline)
      if($complete -lt 5){docker compose --project-name $project -f $compose logs --no-color | Set-Content -Encoding utf8 (Join-Path $results "$runId-console.log");throw "Timed out waiting for all language node summaries: $runId"}
      docker compose --project-name $project -f $compose logs --no-color | Set-Content -Encoding utf8 (Join-Path $results "$runId-console.log")
      if($LASTEXITCODE -ne 0){throw "Log collection failed: $runId"}
    }finally{docker compose --project-name $project -f $compose down | Out-Null}
  }
}
Write-Host "Completed language runs. Raw data is in $results"
