<#
.SYNOPSIS
    Securely initialize PostgreSQL database, dedicated app role, and backend/.env
    without echoing or logging any credentials. Safe to rerun after partial runs.
#>

$ErrorActionPreference = "Stop"

$psqlPath = "C:\Program Files\PostgreSQL\16\bin\psql.exe"
if (-not (Test-Path $psqlPath)) {
    $cmd = Get-Command psql -ErrorAction SilentlyContinue
    if ($cmd) {
        $psqlPath = $cmd.Source
    } else {
        Write-Error "psql.exe was not found. Ensure PostgreSQL 16 is installed."
        exit 1
    }
}

function New-RandomToken([int]$ByteCount) {
    $bytes = New-Object byte[] $ByteCount
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($bytes)
    } finally {
        $rng.Dispose()
    }
    return ([System.BitConverter]::ToString($bytes) -replace "-", "").ToLowerInvariant()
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

function Invoke-PsqlScalar {
    param(
        [string]$User,
        [string]$Database,
        [string]$Sql,
        [string]$HostName = "localhost",
        [string]$Port = "5432"
    )
    $raw = $Sql | & $psqlPath -h $HostName -p $Port -U $User -d $Database -w -v ON_ERROR_STOP=1 -tA
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        throw "psql command failed (exit code $exitCode) against database '$Database' as user '$User'."
    }
    if ($null -eq $raw) {
        return ""
    }
    $joined = ($raw | ForEach-Object { if ($null -ne $_) { $_.ToString() } }) -join "`n"
    return $joined.Trim()
}

function Invoke-PsqlNonQuery {
    param(
        [string]$User,
        [string]$Database,
        [string]$Sql,
        [string]$HostName = "localhost",
        [string]$Port = "5432"
    )
    $Sql | & $psqlPath -h $HostName -p $Port -U $User -d $Database -w -v ON_ERROR_STOP=1 | Out-Null
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        throw "psql SQL execution failed (exit code $exitCode) against database '$Database' as user '$User'."
    }
}

$appUser = "career_app"
$dbName = "career_assistant"
$dbHost = "localhost"
$dbPort = "5432"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$envFile = Join-Path $scriptDir ".env"

# Preserve existing backend/.env credentials if already configured
$existingAppPassword = $null
$existingJwtSecret = $null
if (Test-Path $envFile) {
    foreach ($line in (Get-Content -Path $envFile)) {
        if ($line -match '^DATABASE_URL=postgresql\+psycopg://([^:]+):([^@]+)@') {
            if ($matches[1] -eq $appUser) {
                $existingAppPassword = $matches[2]
            }
        } elseif ($line -match '^JWT_SECRET_KEY=(.+)$') {
            $candidateSecret = $matches[1].Trim()
            if (-not [string]::IsNullOrWhiteSpace($candidateSecret)) {
                $existingJwtSecret = $candidateSecret
            }
        }
    }
}

Write-Host "PostgreSQL CLI detected at: $psqlPath"
$securePgPass = Read-Host -Prompt "Enter the PostgreSQL 'postgres' superuser password (input hidden)" -AsSecureString
$pgPassword = ConvertFrom-SecureToPlain $securePgPass

if ([string]::IsNullOrEmpty($pgPassword)) {
    Write-Error "Empty password provided. Aborting without changes."
    exit 1
}

$appPassword = if ($existingAppPassword) { $existingAppPassword } else { New-RandomToken -ByteCount 24 }
$jwtSecret = if ($existingJwtSecret) { $existingJwtSecret } else { New-RandomToken -ByteCount 32 }

try {
    $env:PGPASSWORD = $pgPassword

    # 1. Verify superuser authentication first (fail fast on bad password)
    $ping = Invoke-PsqlScalar -User "postgres" -Database "postgres" -Sql "SELECT 1;"
    if ($ping -ne "1") {
        throw "Could not verify superuser connection to PostgreSQL."
    }

    # 2. Create dedicated non-superuser role if missing; preserve existing credentials if valid
    $roleExists = Invoke-PsqlScalar -User "postgres" -Database "postgres" -Sql "SELECT 1 FROM pg_roles WHERE rolname = '$appUser';"
    if ($roleExists -eq "1") {
        if ($existingAppPassword) {
            Write-Host "Role '$appUser' already exists; preserving existing credentials."
        } else {
            Write-Host "Role '$appUser' exists without local backend/.env; updating role password."
            $escapedAppPass = $appPassword.Replace("'", "''")
            Invoke-PsqlNonQuery -User "postgres" -Database "postgres" -Sql "ALTER ROLE $appUser WITH LOGIN PASSWORD '$escapedAppPass';"
            $escapedAppPass = $null
        }
    } else {
        $escapedAppPass = $appPassword.Replace("'", "''")
        Invoke-PsqlNonQuery -User "postgres" -Database "postgres" -Sql "CREATE ROLE $appUser WITH LOGIN PASSWORD '$escapedAppPass' NOSUPERUSER NOCREATEDB NOCREATEROLE;"
        $escapedAppPass = $null
        Write-Host "Created dedicated application role '$appUser'."
    }

    # 3. Create database if missing; preserve existing database
    $dbExists = Invoke-PsqlScalar -User "postgres" -Database "postgres" -Sql "SELECT 1 FROM pg_database WHERE datname = '$dbName';"
    if ($dbExists -eq "1") {
        Write-Host "Database '$dbName' already exists; preserving existing database."
    } else {
        Invoke-PsqlNonQuery -User "postgres" -Database "postgres" -Sql "CREATE DATABASE $dbName OWNER $appUser;"
        Write-Host "Created database '$dbName'."
    }

    # 4. Ensure schema and default privileges for Alembic and FastAPI
    $grantSql = @"
GRANT ALL PRIVILEGES ON DATABASE $dbName TO $appUser;
GRANT USAGE, CREATE ON SCHEMA public TO $appUser;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO $appUser;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO $appUser;
"@
    Invoke-PsqlNonQuery -User "postgres" -Database $dbName -Sql $grantSql

    # 5. Verify dedicated application user authentication and database access
    $env:PGPASSWORD = $appPassword
    $verify = Invoke-PsqlScalar -User $appUser -Database $dbName -Sql "SELECT current_user || ':' || current_database();"
    if ($verify -ne "${appUser}:${dbName}") {
        throw "Verification query as '$appUser' against '$dbName' failed."
    }

    # 6. Write backend/.env only if missing or incomplete (never overwrite valid JWT/DB config, never touch career_assistant/.env)
    if (-not (Test-Path $envFile) -or -not $existingAppPassword -or -not $existingJwtSecret) {
        $envContent = @"
DATABASE_URL=postgresql+psycopg://${appUser}:${appPassword}@${dbHost}:${dbPort}/${dbName}
JWT_SECRET_KEY=${jwtSecret}
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
"@
        [System.IO.File]::WriteAllText($envFile, $envContent, (New-Object System.Text.UTF8Encoding($false)))
        Write-Host "Wrote backend/.env configuration."
    } else {
        Write-Host "Preserved existing backend/.env configuration."
    }

    Write-Host "SUCCESS: Database '$dbName', role '$appUser', and backend/.env verified."
} finally {
    $env:PGPASSWORD = $null
    Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue
    $pgPassword = $null
    $appPassword = $null
    $existingAppPassword = $null
    $jwtSecret = $null
    $existingJwtSecret = $null
}
