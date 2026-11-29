<#
.SYNOPSIS
  1-Click Installer for Dragonfly SAP2000 Multi-Agent Plugin & MCP Server (Antigravity)
  Supports SAP2000 v15/v16 through v26+ (64-bit & 32-bit) on Windows.
#>
$ErrorActionPreference = "Stop"

$RepoDir     = Split-Path -Parent $MyInvocation.MyCommand.Path
$GeminiCfg   = Join-Path $env:USERPROFILE ".gemini\config"
$PluginDst   = Join-Path $GeminiCfg "plugins\dragonfly"
$BackendDst  = Join-Path $PluginDst "backend"
$VenvDir     = Join-Path $BackendDst ".venv"
$VenvPython  = Join-Path $VenvDir "Scripts\python.exe"
$McpCfgPath  = Join-Path $GeminiCfg "mcp_config.json"

Write-Host "[1/5] Kiem tra moi truong Python & Node.js..." -ForegroundColor Cyan
$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pyCmd) {
    Write-Host "LOI: Khong tim thay Python 3.10+. Hay cai Python tu https://www.python.org/downloads/ (tick Add to PATH)." -ForegroundColor Red
    exit 1
}
$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
if (-not $nodeCmd) {
    Write-Host "CANH BAO: Khong tim thay Node.js. Bang giao dien Dragonfly UI can Node.js (https://nodejs.org/)." -ForegroundColor Yellow
}
Write-Host "  Python: $(python --version)" -ForegroundColor Gray
if ($nodeCmd) { Write-Host "  Node.js: $(node --version)" -ForegroundColor Gray }

Write-Host "[2/5] Cai dat Plugin Dragonfly (6 Agents + /dragonfly + UI Panel)..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $PluginDst | Out-Null
New-Item -ItemType Directory -Force -Path $BackendDst | Out-Null

$PluginSrc = Join-Path $RepoDir "plugin"
Copy-Item -Path (Join-Path $PluginSrc "*") -Destination $PluginDst -Recurse -Force

$BackendFiles = @(
    "sap2000_engine.py",
    "mcp_server.py",
    "data_readers.py",
    "pipeline_runner.py",
    "dragonfly_state.py",
    "test_sap2000.py",
    "requirements.txt"
)
foreach ($f in $BackendFiles) {
    $src = Join-Path $RepoDir $f
    if (Test-Path $src) {
        Copy-Item -Path $src -Destination (Join-Path $BackendDst $f) -Force
    }
}

Write-Host "[3/5] Tao moi truong ao Python (.venv) & cai dat thu vien..." -ForegroundColor Cyan
if (-not (Test-Path $VenvPython)) {
    & python -m venv $VenvDir
}
& $VenvPython -m pip install --upgrade pip --quiet
& $VenvPython -m pip install -r (Join-Path $BackendDst "requirements.txt") --quiet
Write-Host "  Da cai xong: mcp, comtypes, openpyxl, python-docx, pydantic" -ForegroundColor Green

Write-Host "[4/5] Dang ky MCP Server 'sap2000' vao mcp_config.json..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $GeminiCfg | Out-Null
if (Test-Path $McpCfgPath) {
    Copy-Item -Path $McpCfgPath -Destination "$McpCfgPath.bak" -Force
    try {
        $cfg = Get-Content $McpCfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
    } catch {
        $cfg = [PSCustomObject]@{ mcpServers = [PSCustomObject]@{} }
    }
} else {
    $cfg = [PSCustomObject]@{ mcpServers = [PSCustomObject]@{} }
}

if (-not $cfg.mcpServers) {
    $cfg | Add-Member -MemberType NoteProperty -Name "mcpServers" -Value ([PSCustomObject]@{}) -Force
}

$sapEntry = [PSCustomObject]@{
    command = $VenvPython
    args    = @((Join-Path $BackendDst "mcp_server.py"))
    env     = [PSCustomObject]@{
        PYTHONIOENCODING  = "utf-8"
        PYTHONPATH        = $BackendDst
        DRAGONFLY_SAP_DIR = $BackendDst
    }
}
$cfg.mcpServers | Add-Member -MemberType NoteProperty -Name "sap2000" -Value $sapEntry -Force
$cfg | ConvertTo-Json -Depth 10 | Set-Content -Path $McpCfgPath -Encoding UTF8
Write-Host "  Da cap nhat: $McpCfgPath" -ForegroundColor Green

Write-Host "[5/5] Kiem tra phien ban SAP2000 tren may..." -ForegroundColor Cyan
& $VenvPython -c "import sys; sys.path.insert(0, r'$BackendDst'); import sap2000_engine as e; ins = e._find_sap2000_installs(); print('  SAP2000 tim thay:', ins if ins else 'Chua tim thay (co the dat bien moi truong SAP2000_PATH)')"

Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host "  CAI DAT THANH CONG PLUGIN DRAGONFLY + SAP2000 MCP!" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green
Write-Host "Cach su dung trong Antigravity:"
Write-Host "  1. Khoi dong lai Antigravity (hoac reload MCP Servers)."
Write-Host "  2. Mo bang ben hong: Plugins -> Dragonfly."
Write-Host "  3. Go lenh /dragonfly kem video/ban ve/file .sdb + Excel de tu dong chay SAP2000!"
