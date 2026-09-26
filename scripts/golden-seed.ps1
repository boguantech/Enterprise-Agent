[CmdletBinding()]
param(
    [ValidateSet("Build", "Refresh", "Rollback", "Status")]
    [string]$Action = "Status",
    [ValidateSet("pre-build", "pre-refresh")]
    [string]$Snapshot = "pre-refresh"
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
# The ROOT compose file. This script used to drive docker/content/docker-compose.yml
# and its legacy service names (api / nginx / content-worker-novnc) with
# content_feat_submit_adapters_goldenseed_* volumes. That stack is not what runs;
# the unified stack is docker-compose.yml, and the golden secrets reach content-api
# through the ./golden-secrets bind mount the root file already declares.
$composeFile = Join-Path $repoRoot "docker-compose.yml"
# The secrets live in the ./golden-secrets host bind that the root compose mounts
# into content-api, NOT in the legacy project's named volume. They used to be split:
# this script wrote content_feat_submit_adapters_goldenseed_secrets while the running
# container read ./golden-secrets, so a refresh only took effect if the two happened
# to hold the same bytes. One store now.
$goldenSecretsDir = Join-Path $repoRoot "golden-secrets"
$goldenSeedsDir = Join-Path $repoRoot "golden-seeds"

function Invoke-ContentCompose {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
    & docker compose -f $composeFile @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Content Compose command failed"
    }
}

function Ensure-GoldenVolumes {
    foreach ($directory in @($goldenSecretsDir, $goldenSeedsDir)) {
        if (-not (Test-Path $directory)) {
            New-Item -ItemType Directory -Path $directory -Force | Out-Null
        }
    }
}

function Set-PrivateGoldenValue {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$Value
    )
    if ([string]::IsNullOrWhiteSpace($Value)) {
        throw "Required local Golden Seed value is not configured"
    }
    & docker run --rm `
        -e "GOLDEN_SEED_NAME=$Name" `
        -e "GOLDEN_SEED_VALUE=$Value" `
        -v "${goldenSecretsDir}:/golden-secrets" `
        alpine:3.20 sh -ceu 'umask 077; touch /golden-secrets/providers.env; tmp=$(mktemp); grep -v "^${GOLDEN_SEED_NAME}=" /golden-secrets/providers.env > "$tmp" || true; echo "$GOLDEN_SEED_NAME=$GOLDEN_SEED_VALUE" >> "$tmp"; mv "$tmp" /golden-secrets/providers.env; chown 10001:10001 /golden-secrets/providers.env; chmod 0400 /golden-secrets/providers.env'
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to update private Golden Seed volume"
    }
}

function Sync-HostGoldenInputs {
    $codexKey = [Environment]::GetEnvironmentVariable("GOLDEN_SEED_CODEX_API_KEY", "User")
    $accountPassword = [Environment]::GetEnvironmentVariable("GOLDEN_SEED_ACCOUNT_PASSWORD", "User")
    if ([string]::IsNullOrWhiteSpace($codexKey)) {
        throw "Set the user-level GOLDEN_SEED_CODEX_API_KEY before building Golden Seed"
    }
    if ([string]::IsNullOrWhiteSpace($accountPassword)) {
        throw "Set the user-level GOLDEN_SEED_ACCOUNT_PASSWORD before building Golden Seed"
    }
    Set-PrivateGoldenValue -Name "GOLDEN_SEED_CODEX_API_KEY" -Value $codexKey
    Set-PrivateGoldenValue -Name "GOLDEN_SEED_CODEX_BASE_URL" -Value "https://www.codexapis.com/v1"
    Set-PrivateGoldenValue -Name "GOLDEN_SEED_CODEX_MODEL" -Value "gpt-5.6-terra"
    Set-PrivateGoldenValue -Name "GOLDEN_SEED_ACCOUNT_PASSWORD" -Value $accountPassword
}

function Start-GoldenCore {
    Invoke-ContentCompose stop content-api content-worker content-worker-novnc oransim pi-runtime dam-api dam-worker frontend
    Invoke-ContentCompose -Arguments @("up", "-d", "--force-recreate", "postgres")
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        & docker compose -f $composeFile exec -T postgres sh -ceu 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
        if ($LASTEXITCODE -eq 0) {
            return
        }
        Start-Sleep -Seconds 2
    }
    throw "Content Postgres did not become healthy"
}

function Save-GoldenDump {
    param(
        [Parameter(Mandatory = $true)][ValidateSet("golden", "pre-build", "pre-refresh")][string]$Name,
        [Parameter(Mandatory = $true)][ValidateSet("data", "backup")][string]$VolumeKind
    )
    $directory = if ($VolumeKind -eq "data") { "/golden-seed-data" } else { "/golden-seed-backup" }
    & docker compose -f $composeFile exec -T postgres sh -ceu "umask 077; pg_dump -Fc -U `"`$POSTGRES_USER`" `"`$POSTGRES_DB`" > `"$directory/$Name.dump`""
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to create private Golden Seed database snapshot"
    }
}

function Show-GoldenCounts {
    & docker compose -f $composeFile exec -T postgres sh -ceu 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT (SELECT count(*) FROM workspaces), (SELECT count(*) FROM users), (SELECT count(*) FROM task_runs)"'
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to read Golden Seed verification counts"
    }
}

function Restore-GoldenDump {
    param(
        [Parameter(Mandatory = $true)][ValidateSet("golden", "pre-build", "pre-refresh")][string]$Name,
        [Parameter(Mandatory = $true)][ValidateSet("data", "backup")][string]$VolumeKind
    )
    $directory = if ($VolumeKind -eq "data") { "/golden-seed-data" } else { "/golden-seed-backup" }
    Invoke-ContentCompose stop content-api content-worker content-worker-novnc oransim pi-runtime dam-api dam-worker frontend
    & docker compose -f $composeFile exec -T postgres sh -ceu "test -s `"$directory/$Name.dump`"; pg_restore --clean --if-exists --no-owner -U `"`$POSTGRES_USER`" -d `"`$POSTGRES_DB`" `"$directory/$Name.dump`""
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to restore private Golden Seed database snapshot"
    }
    Invoke-ContentCompose -Arguments @("up", "-d", "postgres")
}

function Invoke-GoldenApi {
    param([Parameter(Mandatory = $true)][string]$Command)
    & docker compose -f $composeFile run --rm --no-deps -e PYTHONPATH=/app content-api python /app/scripts/golden_seed.py $Command
    if ($LASTEXITCODE -ne 0) {
        throw "Golden Seed API validation failed"
    }
}

function Invoke-GoldenCuration {
    & docker compose -f $composeFile run --rm --no-deps -e PYTHONPATH=/app content-api python /app/scripts/golden_seed.py curate --apply
    if ($LASTEXITCODE -ne 0) {
        throw "Golden Seed curation failed"
    }
}

Ensure-GoldenVolumes

switch ($Action) {
    "Build" {
        Sync-HostGoldenInputs
        Start-GoldenCore
        $backupCreated = $false
        try {
            Save-GoldenDump -Name "pre-build" -VolumeKind "backup"
            $backupCreated = $true
            Invoke-GoldenCuration
            Show-GoldenCounts
            Save-GoldenDump -Name "golden" -VolumeKind "data"
            Show-GoldenCounts
            Invoke-GoldenApi -Command "verify"
        }
        catch {
            if ($backupCreated) {
                Restore-GoldenDump -Name "pre-build" -VolumeKind "backup"
            }
            throw
        }
    }
    "Refresh" {
        Start-GoldenCore
        $backupCreated = $false
        try {
            Save-GoldenDump -Name "pre-refresh" -VolumeKind "backup"
            $backupCreated = $true
            Restore-GoldenDump -Name "golden" -VolumeKind "data"
            Invoke-GoldenApi -Command "provision"
            Invoke-GoldenApi -Command "verify-network"
            Invoke-ContentCompose -Arguments @("up", "-d")
        }
        catch {
            if ($backupCreated) {
                Restore-GoldenDump -Name "pre-refresh" -VolumeKind "backup"
            }
            throw
        }
    }
    "Rollback" {
        Start-GoldenCore
        Restore-GoldenDump -Name $Snapshot -VolumeKind "backup"
        Invoke-ContentCompose -Arguments @("up", "-d")
    }
    "Status" {
        Start-GoldenCore
        Invoke-GoldenApi -Command "verify"
    }
}
