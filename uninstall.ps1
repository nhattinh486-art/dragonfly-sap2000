<#
.SYNOPSIS
  Clean Uninstaller for Dragonfly SAP2000 Plugin & MCP Server
#>
$ErrorActionPreference = "Stop"

$GeminiCfg  = Join-Path $env:USERPROFILE ".gemini\config"
$PluginDst  = Join-Path $GeminiCfg "plugins\dragonfly"
$McpCfgPath = Join-Path $GeminiCfg "mcp_config.json"

if (Test-Path $PluginDst) {
    Remove-Item -Recurse -Force $PluginDst
    Write-Host "Da go thu muc plugin: $PluginDst" -ForegroundColor Yellow
}

if (Test-Path $McpCfgPath) {
    $cfg = Get-Content $McpCfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($cfg.mcpServers -and ($cfg.mcpServers.PSObject.Properties.Name -contains "sap2000")) {
        $cfg.mcpServers.PSObject.Properties.Remove("sap2000")
        $cfg | ConvertTo-Json -Depth 10 | Set-Content -Path $McpCfgPath -Encoding UTF8
        Write-Host "Da xoa muc 'sap2000' khoi $McpCfgPath" -ForegroundColor Yellow
    }
}

Write-Host "Hoan tat go cai dat Dragonfly!" -ForegroundColor Green
