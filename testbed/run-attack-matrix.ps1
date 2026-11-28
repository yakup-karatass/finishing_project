param(
  [ValidateSet('all','fuzzy_main','fuzzy_compact','fuzzy_geo')][string]$Architecture='all',
  [ValidateSet('all','none','blackhole','grayhole','sinkhole','wormhole','flooding','ddos')][string]$Attack='all',
  [ValidateSet('all','fuzzy_only','mappo','fmappo','hybrid')][string]$Policy='all',
  [int]$RunSeconds=20,
  [int]$Repeats=3,
  [int]$AttackNode=2,
  [double]$GrayDropFraction=0.5,
  [int]$FloodPps=10,
  [switch]$ResumeCompleted
)
$ErrorActionPreference='Continue'
$compose=Join-Path $PSScriptRoot 'docker-compose.yml'
$root=Split-Path $PSScriptRoot -Parent
$data=Join-Path $root 'data'
$env:DOCKER_CONFIG=Join-Path $root '.docker-cli'
$env:NODE_IMAGE='finishing-project-node:fmappo-test'
New-Item -ItemType Directory -Force -Path $data | Out-Null
docker info --format '{{.ServerVersion}}' | Out-Host
if($LASTEXITCODE -ne 0){throw 'Docker engine unavailable.'}
docker image inspect $env:NODE_IMAGE *> $null
if($LASTEXITCODE -ne 0){
  Write-Host "Building the reusable local image $env:NODE_IMAGE once"
  docker compose --project-name manet-attack-image -f $compose build
  if($LASTEXITCODE -ne 0){throw 'Could not build the local node image.'}
}
$architectures=if($Architecture -eq 'all'){@('fuzzy_main','fuzzy_compact','fuzzy_geo')}else{@($Architecture)}
$attacks=if($Attack -eq 'all'){@('none','blackhole','grayhole','sinkhole','wormhole','flooding','ddos')}else{@($Attack)}
$policies=if($Policy -eq 'all'){@('fuzzy_only','mappo','fmappo')}else{@($Policy)}
foreach($arch in $architectures){
  foreach($policyMode in $policies){
    foreach($attackMode in $attacks){
      $env:ARCH=$arch; $env:METRICS='M2'; $env:POLICY_MODE=$policyMode; $env:ATTACK_MODE=$attackMode
      $env:ATTACK_NODE=[string]$AttackNode; $env:GRAY_DROP_FRACTION=[string]$GrayDropFraction; $env:ATTACK_FLOOD_PPS=[string]$FloodPps
      $env:RATE_PPS='5'; $env:RUN_SECONDS=[string]$RunSeconds
      for($rep=1;$rep -le $Repeats;$rep++){
        if($ResumeCompleted){
          $pattern="attack-$arch-$policyMode-$attackMode-r$rep-*-node-*.jsonl"
          $existing=Get-ChildItem $data -Filter $pattern -ErrorAction SilentlyContinue
          $groups=$existing | Group-Object { $_.Name -replace '-node-[1-5]\.jsonl$','' }
          $completeRun=$false
          foreach($g in $groups){if(@($g.Group | ForEach-Object { if($_.Name -match '-node-([1-5])\.jsonl$'){$matches[1]} } | Sort-Object -Unique).Count -eq 5){$completeRun=$true;break}}
          if($completeRun){Write-Host "Skipping completed $arch / $policyMode / $attackMode / repeat $rep";continue}
        }
        $stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
        $runId='attack-{0}-{1}-{2}-r{3}-{4}' -f $arch,$policyMode,$attackMode,$rep,$stamp
        $project=('manet-'+$runId).ToLower()
        $log=Join-Path $data "$runId-compose.log"
        Write-Host "Running $runId ($RunSeconds s)"
        try{
          docker compose --project-name $project -f $compose up --no-build -d *> $log
          if($LASTEXITCODE -ne 0){Get-Content $log -Tail 60;throw "Compose failed: $runId"}
          Start-Sleep -Seconds ($RunSeconds+3)
          $complete=0
          for($node=1;$node -le 5;$node++){
            $nodeLog=Join-Path $data "$runId-node-$node.jsonl"
            $output=docker compose --project-name $project -f $compose logs --no-color "node$node" 2>$null
            $summaryLine=$output | Where-Object { $_ -match '\{"type":"summary"' } | Select-Object -Last 1
            if($summaryLine){
              $json=$summaryLine.Substring($summaryLine.IndexOf('{'))
              try{$event=$json | ConvertFrom-Json -ErrorAction Stop; $record=@{time=[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds();node=$node;event=$event}|ConvertTo-Json -Compress -Depth 12; Set-Content -Path $nodeLog -Value $record -Encoding utf8; $complete++}catch{Write-Warning "Could not parse node $node summary for $runId"}
            }
          }
          docker compose --project-name $project -f $compose logs --no-color | Set-Content -Encoding utf8 (Join-Path $data "$runId-console.log")
          if($complete -lt 5){throw "Timed out waiting for five node summaries: $runId ($complete/5)"}
        }finally{
          docker compose --project-name $project -f $compose down | Out-Null
        }
      }
    }
  }
}
Write-Host 'Attack matrix runs complete. Aggregate with: node .\testbed\summarize-attacks.js'
