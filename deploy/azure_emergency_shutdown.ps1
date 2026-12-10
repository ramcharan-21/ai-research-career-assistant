# Emergency safe compute shutdown helper for Azure for Students ($90 alert / financial protection)
param(
    [string]$ResourceGroup = "rg-career-assistant",
    [string]$VmName = "vm-career-assistant",
    [string]$PostgresServer = "pg-career-e3f68f57",
    [string]$AzPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd",
    [switch]$IncludePostgresStop
)

$ErrorActionPreference = "Stop"

Write-Host "Running pre-shutdown safety guard check..."
& "$PSScriptRoot\azure_safety_guard.ps1"

Write-Host "Deallocating VM '$VmName' (compute billing stops; never auto-restarted)..."
& $AzPath vm deallocate --resource-group $ResourceGroup --name $VmName --no-wait

if ($IncludePostgresStop) {
    Write-Host "Stopping Azure PostgreSQL Flexible Server '$PostgresServer'..."
    & $AzPath postgres flexible-server stop --resource-group $ResourceGroup --name $PostgresServer
}

Write-Host ""
Write-Host "SHUTDOWN INITIATED SAFELY."
Write-Host "IMPORTANT: A Standard Static Public IPv4 (~`$3.65/mo) and Managed OS Disk (~`$3.00/mo) continue"
Write-Host "incurring small storage/IP charges until deleted. After downloading verified off-VM backups,"
Write-Host "run 'az group delete -n $ResourceGroup' only when you want `$0.00/mo ongoing usage."

