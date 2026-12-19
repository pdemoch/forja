param([string]$Nexus = (Join-Path $PSScriptRoot '..\..\nexus2'))
$ErrorActionPreference = 'Stop'
$Nexus = (Resolve-Path -LiteralPath $Nexus).Path
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$lab = Join-Path $root '.local\nexus-lab'
$ui = Join-Path $lab 'frontend'
$source = Join-Path $Nexus 'frontend'
$container = 'forja-nexus-lab'
if (!(Test-Path -LiteralPath "$source\node_modules\vite\bin\vite.js")) {throw 'Instale as dependências do frontend do Nexus primeiro.'}
if (!(Test-Path -LiteralPath "$ui\index.html")) {
    New-Item -ItemType Directory -Force -Path $ui,"$lab\state" | Out-Null
    Copy-Item -LiteralPath "$source\src" -Recurse -Destination $ui
    Copy-Item -LiteralPath "$source\package.json","$source\tsconfig.json","$source\eslint.config.js" -Destination $ui
    New-Item -ItemType Junction -Path "$ui\node_modules" -Target "$source\node_modules" | Out-Null
    Copy-Item -LiteralPath "$source\index.html" -Destination $ui
}
Copy-Item -LiteralPath "$PSScriptRoot\pilots\vite.config.ts" -Destination $ui -Force
$exists=docker ps -aq --filter "name=^/$container$"
if (!$exists) {
    docker run -d --name $container -p 127.0.0.1:8031:8000 --workdir /lab --tmpfs /tmp `
      -e DATABASE_URL=sqlite:////tmp/forja-lab.sqlite -e DATA_DIR=/tmp/bronze -e WORKER_REPLICAS=0 `
      -e GOBI_API_URL=http://127.0.0.1:1 -e PROMETHEUS_URL=http://127.0.0.1:1 `
      -e PYTHONPATH=/lab:/agent -e FORJA_MANIFEST=/agent/pilots/nexus.json `
      -v "${PSScriptRoot}:/agent:ro" -v "${Nexus}\backend\app:/lab/app:ro" `
      -v "${Nexus}\backend\app:/project/backend/app:ro" -v "${Nexus}\backend\tests:/project/backend/tests:ro" `
      -v "${ui}\src:/project/frontend/src:ro" -v "${ui}\src:/draft/src" -v "${lab}\state:/state" `
      nexus2-api uvicorn pilots.nexus:app --host 0.0.0.0 --port 8000
} else { docker start $container | Out-Null }
if($LASTEXITCODE){throw 'Falha ao iniciar a API do laboratório.'}
if (!(Get-NetTCPConnection -State Listen -LocalPort 8030 -ErrorAction SilentlyContinue)) {
    $node=(Get-Command node.exe).Source
    $proc=Start-Process -FilePath $node -ArgumentList @('node_modules/vite/bin/vite.js','--force') -WorkingDirectory $ui -WindowStyle Hidden -PassThru -RedirectStandardOutput "$lab\vite.log" -RedirectStandardError "$lab\vite-error.log"
    Set-Content -Encoding ascii -Path "$lab\vite.pid" -Value $proc.Id
}
for($i=0;$i -lt 90;$i++){
    try {
        $status=Invoke-RestMethod http://127.0.0.1:8030/__forja/context -TimeoutSec 3
        if($status.name -eq 'Nexus 2.0'){ Write-Output 'Nexus com FORJA em http://127.0.0.1:8030'; return }
    }catch{}
    Start-Sleep -Seconds 1
}
throw 'Verifique docker logs forja-nexus-lab e .local/nexus-lab/vite-error.log.'
