<#
.SYNOPSIS
    Generate local .env.docker with cryptographic passwords and JWT secret,
    preserving any existing GOOGLE_API_KEY / GEMINI_API_KEY from career_assistant/.env
    without echoing or logging secrets.
#>

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$dockerEnvPath = Join-Path $repoRoot ".env.docker"
$adkEnvPath = Join-Path $repoRoot "career_assistant\.env"

function New-RandomHex([int]$ByteCount) {
    $bytes = New-Object byte[] $ByteCount
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($bytes)
    } finally {
        $rng.Dispose()
    }
    return ([System.BitConverter]::ToString($bytes) -replace "-", "").ToLowerInvariant()
}

# Normalize LF line endings on Linux container shell scripts
foreach ($shFile in @(
    (Join-Path $repoRoot "backend\entrypoint.sh"),
    (Join-Path $repoRoot "docker\postgres\init-app-user.sh")
)) {
    if (Test-Path $shFile) {
        $text = [System.IO.File]::ReadAllText($shFile) -replace "`r`n", "`n"
        [System.IO.File]::WriteAllText($shFile, $text, (New-Object System.Text.UTF8Encoding($false)))
    }
}

if (Test-Path $dockerEnvPath) {
    Write-Host "Preserved existing .env.docker configuration."
    exit 0
}

$pgPass = New-RandomHex -ByteCount 20
$appPass = New-RandomHex -ByteCount 24
$jwtSecret = New-RandomHex -ByteCount 32

$apiLines = New-Object System.Collections.Generic.List[string]
if (Test-Path $adkEnvPath) {
    foreach ($line in [System.IO.File]::ReadAllLines($adkEnvPath)) {
        if ($line -match '^(GOOGLE_API_KEY|GEMINI_API_KEY|GOOGLE_GENAI_USE_VERTEXAI)=') {
            $apiLines.Add($line)
        }
    }
}

$lines = New-Object System.Collections.Generic.List[string]
$lines.Add("POSTGRES_PASSWORD=$pgPass")
$lines.Add("APP_DB_USER=career_app")
$lines.Add("APP_DB_PASSWORD=$appPass")
$lines.Add("APP_DB_NAME=career_assistant")
$lines.Add("ENVIRONMENT=production")
$lines.Add("LOG_LEVEL=INFO")
$lines.Add("DATABASE_URL=postgresql+psycopg://career_app:${appPass}@postgres:5432/career_assistant")
$lines.Add("JWT_SECRET_KEY=$jwtSecret")
$lines.Add('CORS_ORIGINS=["http://localhost:8080","http://127.0.0.1:8080"]')
$lines.Add("WEB_CONCURRENCY=1")
$lines.Add("AUTH_RATE_LIMIT_PER_MINUTE=20")
$lines.Add("AI_RATE_LIMIT_PER_MINUTE=30")
foreach ($apiLine in $apiLines) {
    $lines.Add($apiLine)
}

[System.IO.File]::WriteAllText(
    $dockerEnvPath,
    ($lines -join "`n") + "`n",
    (New-Object System.Text.UTF8Encoding($false))
)

$pgPass = $null; $appPass = $null; $jwtSecret = $null; $apiLines.Clear()
Write-Host "SUCCESS: Created .env.docker safely without printing secrets."

