[CmdletBinding()]
param(
    [string]$TestFile = "golden-seed-multitenant-acceptance.spec.ts",
    [string]$BaseUrl = "http://127.0.0.1:3005",
    [string]$Project = "chromium",
    [string]$Trace = "retain-on-failure",
    [string]$Grep = "",
    [string]$ComposeFile = "docker-compose.yml",
    [string]$ApiService = "content-api"
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$composeFile = Join-Path $repoRoot $ComposeFile

function Read-GoldenAccountPassword {
    $password = & docker compose -f $composeFile exec -T $ApiService sh -lc "grep '^GOLDEN_SEED_ACCOUNT_PASSWORD=' /golden-secrets/providers.env | cut -d= -f2-"
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($password)) {
        throw "Golden Seed 私有卷未提供 GOLDEN_SEED_ACCOUNT_PASSWORD；请先完成 Golden Seed 私有凭据注入。"
    }
    return $password.Trim()
}

function Read-GoldenPostgresRuntime {
    $dbUser = (& docker compose -f $composeFile exec -T postgres printenv POSTGRES_USER).Trim()
    $dbPassword = (& docker compose -f $composeFile exec -T postgres printenv POSTGRES_PASSWORD).Trim()
    $dbName = (& docker compose -f $composeFile exec -T postgres printenv POSTGRES_DB).Trim()
    $credential = "$dbUser|$dbPassword|$dbName"
    $port = & docker compose -f $composeFile port postgres 5432
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($credential) -or [string]::IsNullOrWhiteSpace($port)) {
        throw "Compose 未提供本次验收所需的 Postgres 运行时连接；不得以 API 或 mock 替代 DB 复读。"
    }
    $parts = $credential.Trim().Split('|', 3)
    $portValue = ($port.Trim() -split ':')[-1]
    if ($parts.Count -ne 3 -or [string]::IsNullOrWhiteSpace($portValue)) {
        throw "Compose Postgres 运行时连接格式无效；不得继续验收。"
    }
    return @{ User = $parts[0]; Password = $parts[1]; Database = $parts[2]; Port = $portValue }
}

$password = Read-GoldenAccountPassword
$postgres = Read-GoldenPostgresRuntime
$previousPassword = $env:GOLDEN_SEED_ACCOUNT_PASSWORD
$previousAcceptancePassword = $env:ACCEPTANCE_PASSWORD
$previousBaseUrl = $env:ACCEPTANCE_BASE_URL
$previousEmail = $env:ACCEPTANCE_EMAIL
$previousPgHost = $env:ACCEPTANCE_PGHOST
$previousPgPort = $env:ACCEPTANCE_PGPORT
$previousPgUser = $env:ACCEPTANCE_PGUSER
$previousPgDatabase = $env:ACCEPTANCE_PGDATABASE
$previousPgPassword = $env:ACCEPTANCE_PGPASSWORD
$previousRateLimit = $env:ACCEPTANCE_AUTH_RATE_LIMIT_MAX
try {
    # Keep the credential in the process environment only. Never print it,
    # persist it, or translate it into a repository fixture.
    $env:GOLDEN_SEED_ACCOUNT_PASSWORD = $password
    $env:ACCEPTANCE_PASSWORD = $password
    $env:ACCEPTANCE_BASE_URL = $BaseUrl
    $env:ACCEPTANCE_EMAIL = "golden.super-admin@golden.internal"
    $env:ACCEPTANCE_PGHOST = "127.0.0.1"
    $env:ACCEPTANCE_PGPORT = $postgres.Port
    $env:ACCEPTANCE_PGUSER = $postgres.User
    $env:ACCEPTANCE_PGDATABASE = $postgres.Database
    $env:ACCEPTANCE_PGPASSWORD = $postgres.Password
    # The harness signs in as the same seeded account many times per minute,
    # which legitimately exceeds the production brute-force budget (5/60s per
    # transport identity AND per account). Raise the server-side limit for the
    # run instead of leaving it hard-coded: 429 otherwise surfaces inside the
    # signin form as "Too many requests" and reads as a product failure.
    $env:ACCEPTANCE_AUTH_RATE_LIMIT_MAX = "500"
    Push-Location (Join-Path $repoRoot "frontend")
    try {
        $playwrightArgs = @("exec", "playwright", "test", "tests/$TestFile", "--config", "tests/playwright.config.ts", "--project=$Project", "--retries=0", "--trace", $Trace)
        if (-not [string]::IsNullOrWhiteSpace($Grep)) { $playwrightArgs += @("--grep", $Grep) }
        & pnpm @playwrightArgs
        if ($LASTEXITCODE -ne 0) { throw "Golden Seed browser acceptance failed" }
    }
    finally {
        Pop-Location
    }
}
finally {
    if ($null -eq $previousPassword) { Remove-Item Env:GOLDEN_SEED_ACCOUNT_PASSWORD -ErrorAction SilentlyContinue }
    else { $env:GOLDEN_SEED_ACCOUNT_PASSWORD = $previousPassword }
    if ($null -eq $previousAcceptancePassword) { Remove-Item Env:ACCEPTANCE_PASSWORD -ErrorAction SilentlyContinue }
    else { $env:ACCEPTANCE_PASSWORD = $previousAcceptancePassword }
    if ($null -eq $previousBaseUrl) { Remove-Item Env:ACCEPTANCE_BASE_URL -ErrorAction SilentlyContinue }
    else { $env:ACCEPTANCE_BASE_URL = $previousBaseUrl }
    if ($null -eq $previousEmail) { Remove-Item Env:ACCEPTANCE_EMAIL -ErrorAction SilentlyContinue }
    else { $env:ACCEPTANCE_EMAIL = $previousEmail }
    if ($null -eq $previousPgHost) { Remove-Item Env:ACCEPTANCE_PGHOST -ErrorAction SilentlyContinue }
    else { $env:ACCEPTANCE_PGHOST = $previousPgHost }
    if ($null -eq $previousPgPort) { Remove-Item Env:ACCEPTANCE_PGPORT -ErrorAction SilentlyContinue }
    else { $env:ACCEPTANCE_PGPORT = $previousPgPort }
    if ($null -eq $previousPgUser) { Remove-Item Env:ACCEPTANCE_PGUSER -ErrorAction SilentlyContinue }
    else { $env:ACCEPTANCE_PGUSER = $previousPgUser }
    if ($null -eq $previousPgDatabase) { Remove-Item Env:ACCEPTANCE_PGDATABASE -ErrorAction SilentlyContinue }
    else { $env:ACCEPTANCE_PGDATABASE = $previousPgDatabase }
    if ($null -eq $previousPgPassword) { Remove-Item Env:ACCEPTANCE_PGPASSWORD -ErrorAction SilentlyContinue }
    else { $env:ACCEPTANCE_PGPASSWORD = $previousPgPassword }
    if ($null -eq $previousRateLimit) { Remove-Item Env:ACCEPTANCE_AUTH_RATE_LIMIT_MAX -ErrorAction SilentlyContinue }
    else { $env:ACCEPTANCE_AUTH_RATE_LIMIT_MAX = $previousRateLimit }
}
