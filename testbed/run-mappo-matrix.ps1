param(
  [ValidateSet('all','fuzzy_main','fuzzy_compact','fuzzy_geo')][string]$Architecture='all',
  [int]$RunSeconds=20,
  [int]$Repeats=3
)
$ErrorActionPreference='Continue'
$compose=Join-Path $PSScriptRoot 'docker-compose.yml'
$root=Split-Path $PSScriptRoot -Parent
$results=Join-Path $root 'data'
$env:DOCKER_CONFIG=Join-Path $root '.docker-cli'
New-Item -ItemType Directory -Force -Path $results | Out-Null
if(-not (Test-Path (Join-Path $root 'models\mappo-fuzzy_main.json'))){throw 'Train MAPPO first with: npm run train:mappo'}
docker info --format '{{.ServerVersion}}'
if($LASTEXITCODE -ne 0){throw 'Docker engine is unavailable. Start Docker Desktop and retry.'}
$architectures=if($Architecture -eq 'all'){@('fuzzy_main','fuzzy_compact','fuzzy_geo')}else{@($Architecture)}
foreach($arch in $architectures){
  $env:ARCH=$arch;$env:METRICS='M2';$env:POLICY_MODE='mappo';$env:RATE_PPS='5';$env:RUN_SECONDS=[string]$RunSeconds
  for($rep=1;$rep -le $Repeats;$rep++){
    $runId='mappo-{0}-M2-{1}-{2}' -f $arch,$rep,(Get-Date -Format 'yyyyMMdd-HHmmss')
    $env:RUN_ID=$runId;$project=('manet-'+$runId).ToLower();$log=Join-Path $results "$runId-compose.log"
    Write-Host "Running $runId with the trained local actor and five live UDP node processes"
    try{
      docker compose --project-name $project -f $compose up --build -d *> $log
      if($LASTEXITCODE -ne 0){Get-Content $log -Tail 50;throw "Compose failed: $runId"}
      $deadline=(Get-Date).AddSeconds($RunSeconds+45);$complete=0
      do{
        Start-Sleep -Seconds 1;$complete=0
        for($node=1;$node -le 5;$node++){
          $nodeLog=Join-Path $results "$runId-node-$node.jsonl"
          if((Test-Path $nodeLog) -and (Select-String -Path $nodeLog -Pattern '"type":"summary"' -Quiet)){$complete++}
        }
      }while($complete -lt 5 -and (Get-Date) -lt $deadline)
      docker compose --project-name $project -f $compose logs --no-color | Set-Content -Encoding utf8 (Join-Path $results "$runId-console.log")
      if($complete -lt 5){throw "Timed out waiting for five node summaries: $runId"}
    }finally{docker compose --project-name $project -f $compose down | Out-Null}
  }
}
$env:POLICY_MODE='fuzzy_only'
Write-Host 'MAPPO live matrix complete. Run npm run summarize:mappo:live to aggregate results.'
