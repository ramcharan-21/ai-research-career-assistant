<#
.SYNOPSIS
    Securely reset the PostgreSQL 'postgres' administrator password on Windows
    by backing up pg_hba.conf, temporarily enabling loopback trust auth,
    setting a new password entered interactively (masked), and immediately
    restoring the original pg_hba.conf in a finally block.
#>

$ErrorActionPreference = "Stop"

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
if (-not $isAdmin) {
    Write-Error "Please run this script in an Administrator PowerShell window (Run as Administrator)."
    exit 1
}

$dataDir = "C:\Program Files\PostgreSQL\16\data"
$pgHbaPath = Join-Path $dataDir "pg_hba.conf"
$psqlPath = "C:\Program Files\PostgreSQL\16\bin\psql.exe"
$pgCtlPath = "C:\Program Files\PostgreSQL\16\bin\pg_ctl.exe"
$serviceName = "postgresql-x64-16"

if (-not (Test-Path $pgHbaPath)) {
    Write-Error "Could not find pg_hba.conf at '$pgHbaPath'."
    exit 1
}
if (-not (Test-Path $psqlPath)) {
    Write-Error "Could not find psql.exe at '$psqlPath'."
    exit 1
}

function ConvertFrom-SecureToPlain([System.Security.SecureString]$Secure) {
    $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secure)
    try {
        return [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
    } finally {
        if ($bstr -ne [IntPtr]::Zero) {
            [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
        }
    }
}

$sec1 = Read-Host -Prompt "Enter NEW password for PostgreSQL 'postgres' user (input hidden)" -AsSecureString
$sec2 = Read-Host -Prompt "Confirm NEW password for PostgreSQL 'postgres' user (input hidden)" -AsSecureString

$newPass1 = ConvertFrom-SecureToPlain $sec1
$newPass2 = ConvertFrom-SecureToPlain $sec2

if ([string]::IsNullOrEmpty($newPass1) -or $newPass1.Length -lt 8) {
    $newPass1 = $null; $newPass2 = $null
    Write-Error "Password must be at least 8 characters."
    exit 1
}
if ($newPass1 -cne $newPass2) {
    $newPass1 = $null; $newPass2 = $null
    Write-Error "Passwords do not match. Aborting without modifying pg_hba.conf."
    exit 1
}
$newPass2 = $null

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$backupPath = "${pgHbaPath}.bak_${timestamp}"
Copy-Item -Path $pgHbaPath -Destination $backupPath -Force
Write-Host "Backed up pg_hba.conf to: $backupPath"

$originalBytes = [System.IO.File]::ReadAllBytes($pgHbaPath)
$originalLines = Get-Content -Path $pgHbaPath

$tempLines = foreach ($line in $originalLines) {
    if ($line -match '^\s*host\s+.*\s+(127\.0\.0\.1/32|::1/128)\s+(scram-sha-256|md5|password)\s*$') {
        $line -replace '(scram-sha-256|md5|password)\s*$', 'trust'
    } else {
        $line
    }
}

try {
    [System.IO.File]::WriteAllLines($pgHbaPath, $tempLines, (New-Object System.Text.UTF8Encoding($false)))
    Restart-Service -Name $serviceName -Force

    # Pipe ALTER USER via stdin so the password does not appear in process command-line arguments
    $escapedSqlPass = $newPass1.Replace("'", "''")
    $sql = "ALTER USER postgres WITH PASSWORD '$escapedSqlPass';"
    $sql | & $psqlPath -h 127.0.0.1 -p 5432 -U postgres -d postgres -v ON_ERROR_STOP=1 | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to update password for 'postgres'."
    }
    Write-Host "Updated 'postgres' password."
} finally {
    # Immediately restore original pg_hba.conf and restart service
    [System.IO.File]::WriteAllBytes($pgHbaPath, $originalBytes)
    Restart-Service -Name $serviceName -Force
    Write-Host "Restored original pg_hba.conf password authentication."
}

try {
    $env:PGPASSWORD = $newPass1
    $check = (& $psqlPath -h 127.0.0.1 -p 5432 -U postgres -d postgres -v ON_ERROR_STOP=1 -tAc "SELECT current_user;").Trim()
    if ($check -ne "postgres") {
        throw "Password authentication verification failed after restoring pg_hba.conf."
    }
    Write-Host "SUCCESS: Password reset and scram-sha-256/password authentication verified."
} finally {
    $env:PGPASSWORD = $null
    Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue
    $newPass1 = $null
    $escapedSqlPass = $null
    $sql = $null
}

