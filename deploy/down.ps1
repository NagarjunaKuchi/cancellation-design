param([switch]$Purge)
Set-Location $PSScriptRoot
if ($Purge) { docker compose down -v } else { docker compose down }
