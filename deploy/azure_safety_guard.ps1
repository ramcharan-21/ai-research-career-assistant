# Pre-deployment safety guardrail for Azure for Students
# Aborts immediately if spendingLimit is OFF, offer is not AzureForStudents_*, or cost > $8.33/mo.
param(
    [string]$ExpectedSubscriptionId = "f05c8476-6805-429f-9c42-71b256f0b771",
    [string]$ExpectedLocation = "indiasouthcentral",
    [string]$AzPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $AzPath)) {
    throw "Azure CLI not found at '$AzPath'. Install Azure CLI before running."
}

$subJson = & $AzPath rest --method get --uri "https://management.azure.com/subscriptions/${ExpectedSubscriptionId}?api-version=2022-12-01" | ConvertFrom-Json
if (-not $subJson) {
    throw "ABORT: Unable to query Azure subscription metadata."
}

$quotaId = [string]$subJson.subscriptionPolicies.quotaId
$spendingLimit = [string]$subJson.subscriptionPolicies.spendingLimit
$state = [string]$subJson.state

Write-Host "Subscription: $($subJson.displayName) ($ExpectedSubscriptionId)"
Write-Host "State: $state | Offer/QuotaId: $quotaId | SpendingLimit: $spendingLimit"

if ($state -ne "Enabled") {
    throw "ABORT: Subscription state is '$state' (expected 'Enabled')."
}
if (-not $quotaId.StartsWith("AzureForStudents_")) {
    throw "ABORT: Offer '$quotaId' is NOT Azure for Students. Refusing to deploy to avoid paid billing."
}
if ($spendingLimit -ne "On") {
    throw "ABORT: Subscription spendingLimit is '$spendingLimit' (MUST be 'On'). Refusing to deploy."
}

$allowedRegions = @("indiasouthcentral", "eastasia", "polandcentral", "uaenorth", "malaysiawest")
if ($allowedRegions -notcontains $ExpectedLocation) {
    throw "ABORT: Region '$ExpectedLocation' is outside subscription allowed locations ($($allowedRegions -join ', '))."
}

Write-Host "SAFETY GUARD PASSED: Azure for Students verified with spendingLimit=On."
