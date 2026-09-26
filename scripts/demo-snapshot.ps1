<#
.SYNOPSIS
    Save or restore the demo-data snapshot for the unified platform stack (D26).

.DESCRIPTION
    Decision D26 (docs/playbook/browser-click-acceptance-human.md, section
    "0.2.2 演示数据注入决策") defines the snapshot as the tuple of state that is
    precious but not in git:

      * pg_dump of the ``unified_platform`` database
      * the ``content-uploads`` named volume  (asset binaries, /app/uploads)
      * the ``minio-data`` named volume       (MinIO objects)
      * the host ``demo-assets/`` cache       (CC imagery + SOURCES.md)

    Everything is written to one archive directory that must live OUTSIDE the
    repository: the uploads volume is hundreds of megabytes and the MinIO volume
    must never land in the working tree.  ``-ArchiveDir`` defaults to
    ``$HOME/reset-unified-snapshots`` and the resolved path is always printed.

    ``-Mode Restore`` stops the application services in a safe order
    (workers -> APIs -> frontend -> oransim -> minio; postgres stays up so the
    dump can be applied), restores the database and both volumes and the
    demo-assets cache, brings the stack back up, then VERIFIES:

      1. every expected container reports ``healthy``;
      2. ``http://127.0.0.1:8001/health`` reports status=ok / database=connected;
      3. a live row-count readback for ``knowledge_items``, ``assets``,
         ``kol_profiles`` and ``topic_plans`` is non-zero and equals the counts
         frozen at save time.

    Any failure aborts with a non-zero exit (``$ErrorActionPreference`` = Stop,
    ``throw``).  Restore is re-runnable and refuses to continue when the archive
    is missing or incomplete.  Integrity is checked structurally -- non-empty
    files, a readable ``tar`` listing, a readable ``pg_restore`` table of
    contents and live row counts -- never with content hashes, per the
    repository rule on hash usage.

.PARAMETER Mode
    ``Save`` writes a snapshot; ``Restore`` applies one.

.PARAMETER ArchiveDir
    Snapshot directory, outside the repository.
    Default: ``$HOME/reset-unified-snapshots``.

.PARAMETER ComposeFile
    Compose file relative to the repository root.

.EXAMPLE
    pwsh scripts/demo-snapshot.ps1 -Mode Save

.EXAMPLE
    pwsh scripts/demo-snapshot.ps1 -Mode Restore
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Save", "Restore")]
    [string]$Mode,

    [string]$ArchiveDir,

    [string]$ComposeFile = "docker-compose.yml",
    [string]$PostgresService = "postgres",
    [string]$ApiService = "content-api",
    [string]$UploadsMount = "/app/uploads",
    [string]$UploadsVolumeKey = "content-uploads",
    [string]$MinioService = "minio",
    [string]$MinioMount = "/data",
    [string]$MinioVolumeKey = "minio-data",
    [string]$ApiHealthUrl = "http://127.0.0.1:8001/health",
    [string[]]$ExpectedServices = @(
        "postgres", "minio", "content-api", "content-worker",
        "dam-api", "dam-worker", "dam-folder-worker", "oransim", "frontend"
    ),
    # Stop order: workers first (they hold leases and write), then the APIs,
    # then the read/proxy surfaces, then minio (only needed for its own volume).
    [string[]]$StopOrder = @(
        "content-worker", "dam-worker", "dam-folder-worker",
        "content-api", "dam-api", "frontend", "oransim", "minio"
    ),
    [string[]]$VerifyTables = @("knowledge_items", "assets", "kol_profiles", "topic_plans"),
    [string]$HelperImage = "postgres:16-alpine",
    [int]$HealthTimeoutSeconds = 240
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$composeFilePath = Join-Path $repoRoot $ComposeFile
if (-not (Test-Path $composeFilePath -PathType Leaf)) {
    throw "compose file not found: $composeFilePath"
}

if ([string]::IsNullOrWhiteSpace($ArchiveDir)) {
    $homeDir = if ($env:USERPROFILE) { $env:USERPROFILE }
               elseif ($HOME) { $HOME }
               else { [Environment]::GetFolderPath("UserProfile") }
    $ArchiveDir = Join-Path $homeDir "reset-unified-snapshots"
}
$archiveRoot = [System.IO.Path]::GetFullPath($ArchiveDir)

# The archive must never live in the working tree.  .gitignore is not a licence
# to place a multi-hundred-megabyte uploads volume inside the repository.
$dirSeps = [char[]]@("\", "/")
$repoFull = [System.IO.Path]::GetFullPath($repoRoot).TrimEnd($dirSeps)
$archiveFull = $archiveRoot.TrimEnd($dirSeps)
if ($archiveFull -eq $repoFull -or
    $archiveFull.StartsWith($repoFull + [System.IO.Path]::DirectorySeparatorChar, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "-ArchiveDir '$archiveRoot' is inside the repository '$repoFull'. Choose a destination outside the repository."
}

$dbDir = Join-Path $archiveFull "db"
$volumesDir = Join-Path $archiveFull "volumes"
$demoAssetsDir = Join-Path $archiveFull "demo-assets"
$dbDumpName = "unified_platform.dump"
$dbDumpPath = Join-Path $dbDir $dbDumpName
$uploadsTarPath = Join-Path $volumesDir "content-uploads.tar.gz"
$minioTarPath = Join-Path $volumesDir "minio-data.tar.gz"
$manifestPath = Join-Path $archiveFull "manifest.json"
$repoDemoAssets = Join-Path $repoRoot "demo-assets"

# ---------------------------------------------------------------------------
# docker / docker compose helpers
# ---------------------------------------------------------------------------

function Invoke-Compose {
    # docker compose with the repository compose file; throws on a non-zero exit.
    param([Parameter(Mandatory = $true)][string[]]$Arguments)
    & docker compose -f $composeFilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "docker compose $($Arguments -join ' ') failed with exit code $LASTEXITCODE"
    }
}

function Get-ComposeOutput {
    # As Invoke-Compose but returns stdout as one newline-joined string.
    param([Parameter(Mandatory = $true)][string[]]$Arguments)
    $output = & docker compose -f $composeFilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "docker compose $($Arguments -join ' ') failed with exit code $LASTEXITCODE"
    }
    return ($output -join "`n")
}

function Try-GetServiceContainerId {
    # Container id for a service, running or stopped. $null when the container
    # does not exist at all (e.g. after `docker compose down`).
    param([Parameter(Mandatory = $true)][string]$Service)
    $raw = & docker compose -f $composeFilePath ps -q -a $Service 2>$null
    if ($LASTEXITCODE -ne 0) { return $null }
    $first = @($raw | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }) | Select-Object -First 1
    if ($null -eq $first) { return $null }
    return $first.Trim()
}

function Get-MountVolumeName {
    # Named volume backing a mount point of a container, or $null.
    param(
        [string]$ContainerId,
        [Parameter(Mandatory = $true)][string]$Destination
    )
    if ([string]::IsNullOrWhiteSpace($ContainerId)) { return $null }
    $raw = & docker inspect $ContainerId --format "{{json .Mounts}}"
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace(($raw -join ""))) { return $null }
    $mounts = ($raw -join "`n") | ConvertFrom-Json
    $match = $mounts | Where-Object { $_.Destination -eq $Destination } | Select-Object -First 1
    if ($match) { return $match.Name }
    return $null
}

function Resolve-VolumeName {
    # Authoritative volume name from the live container; falls back to the
    # compose default naming so Restore still works when the containers were
    # removed by `docker compose down` (volumes survive that).
    param(
        [Parameter(Mandatory = $true)][string]$Service,
        [Parameter(Mandatory = $true)][string]$Destination,
        [Parameter(Mandatory = $true)][string]$VolumeKey
    )
    $cid = Try-GetServiceContainerId -Service $Service
    $name = Get-MountVolumeName -ContainerId $cid -Destination $Destination
    if (-not [string]::IsNullOrWhiteSpace($name)) { return $name }
    $projectName = ((Get-ComposeOutput -Arguments @("config", "--format", "json")) | ConvertFrom-Json).name
    if ([string]::IsNullOrWhiteSpace($projectName)) {
        throw "unable to resolve the volume for service '$Service' ($Destination); is the stack created?"
    }
    return "${projectName}_$VolumeKey"
}

function Get-DatabaseIdentity {
    $user = (Get-ComposeOutput -Arguments @("exec", "-T", $PostgresService, "printenv", "POSTGRES_USER")).Trim()
    $dbName = (Get-ComposeOutput -Arguments @("exec", "-T", $PostgresService, "printenv", "POSTGRES_DB")).Trim()
    if ([string]::IsNullOrWhiteSpace($user) -or [string]::IsNullOrWhiteSpace($dbName)) {
        throw "unable to read POSTGRES_USER/POSTGRES_DB from the '$PostgresService' container"
    }
    return @{ User = $user; Database = $dbName }
}

function Get-ServiceHealthState {
    param([Parameter(Mandatory = $true)][string]$Service)
    $cid = Try-GetServiceContainerId -Service $Service
    if (-not $cid) { return "missing" }
    $state = & docker inspect $cid --format "{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}"
    if ($LASTEXITCODE -ne 0) { return "unknown" }
    return ($state -join "").Trim()
}

function Wait-ForServiceHealth {
    param(
        [Parameter(Mandatory = $true)][string[]]$Services,
        [int]$TimeoutSeconds = 240
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    $latest = @{}
    while ((Get-Date) -lt $deadline) {
        $allHealthy = $true
        foreach ($service in $Services) {
            $state = Get-ServiceHealthState -Service $service
            $latest[$service] = $state
            if ($state -ne "healthy") { $allHealthy = $false }
        }
        if ($allHealthy) { return }
        Start-Sleep -Seconds 3
    }
    $summary = ($Services | ForEach-Object { "$_=$($latest[$_])" }) -join ", "
    throw "services did not become healthy within ${TimeoutSeconds}s: $summary"
}

function Format-Size {
    param([Parameter(Mandatory = $true)][string]$Path)
    $item = Get-Item $Path
    $bytes = if ($item.PSIsContainer) {
        $sum = Get-ChildItem -Path $Path -Recurse -File | Measure-Object -Property Length -Sum
        if ($null -eq $sum.Sum) { 0 } else { $sum.Sum }
    } else { $item.Length }
    if ($bytes -ge 1GB) { return ("{0:N2} GB" -f ($bytes / 1GB)) }
    if ($bytes -ge 1MB) { return ("{0:N2} MB" -f ($bytes / 1MB)) }
    if ($bytes -ge 1KB) { return ("{0:N2} KB" -f ($bytes / 1KB)) }
    return ("{0} B" -f $bytes)
}

# ---------------------------------------------------------------------------
# database readback
# ---------------------------------------------------------------------------

function Get-TableCounts {
    param([Parameter(Mandatory = $true)][string[]]$Tables)
    $identity = Get-DatabaseIdentity
    $union = ($Tables | ForEach-Object { "SELECT '$_'::text AS t, count(*)::bigint AS c FROM `"$_`"" }) -join " UNION ALL "
    $sql = "SELECT json_object_agg(t, c) FROM ($union) s"
    $raw = Get-ComposeOutput -Arguments @("exec", "-T", $PostgresService, "psql", "-U", $identity.User, "-d", $identity.Database, "-tAc", $sql)
    $text = ($raw -join "`n").Trim()
    if ([string]::IsNullOrWhiteSpace($text)) {
        throw "database count readback returned nothing for tables: $($Tables -join ', ')"
    }
    return ($text | ConvertFrom-Json)
}

function Assert-DataReadback {
    param(
        [Parameter(Mandatory = $true)][string[]]$Tables,
        $ExpectedCounts
    )
    $counts = Get-TableCounts -Tables $Tables
    $failures = New-Object System.Collections.Generic.List[string]
    foreach ($table in $Tables) {
        $actual = [int64]$counts.$table
        if ($actual -le 0) {
            $failures.Add("$table=$actual (expected a non-zero count)")
            continue
        }
        if ($null -ne $ExpectedCounts) {
            $expected = $ExpectedCounts.$table
            if ($null -ne $expected -and $actual -ne [int64]$expected) {
                $failures.Add("$table=$actual but the snapshot recorded $expected")
                continue
            }
        }
        Write-Host ("  readback {0,-16} {1,6}" -f $table, $actual)
    }
    if ($failures.Count -gt 0) {
        throw "database readback failed:`n  - " + ($failures -join "`n  - ")
    }
}

# ---------------------------------------------------------------------------
# volume archives
# ---------------------------------------------------------------------------

function Save-VolumeTar {
    param(
        [Parameter(Mandatory = $true)][string]$Volume,
        [Parameter(Mandatory = $true)][string]$OutFile
    )
    $outDir = Split-Path -Parent $OutFile
    $outName = Split-Path -Leaf $OutFile
    if (Test-Path $OutFile) { Remove-Item -Force $OutFile }
    & docker run --rm -v "${Volume}:/from:ro" -v "${outDir}:/to" $HelperImage sh -c "tar czf /to/${outName} -C /from ."
    if ($LASTEXITCODE -ne 0) {
        throw "volume snapshot failed for '$Volume'"
    }
    if (-not (Test-Path $OutFile) -or (Get-Item $OutFile).Length -le 0) {
        throw "volume snapshot produced no data for '$Volume'"
    }
}

function Restore-VolumeTar {
    param(
        [Parameter(Mandatory = $true)][string]$Volume,
        [Parameter(Mandatory = $true)][string]$InFile
    )
    $inDir = Split-Path -Parent $InFile
    $inName = Split-Path -Leaf $InFile
    # Clear the volume first so the restored state is exactly the snapshot:
    # files deleted since the snapshot must not survive a restore, which is what
    # makes the operation idempotent.
    & docker run --rm -v "${Volume}:/to" -v "${inDir}:/from:ro" $HelperImage sh -c "rm -rf /to/* /to/.[!.]* /to/..?* 2>/dev/null; tar xzf /from/${inName} -C /to"
    if ($LASTEXITCODE -ne 0) {
        throw "volume restore failed for '$Volume'"
    }
}

function Test-TarReadable {
    param([Parameter(Mandatory = $true)][string]$ArchiveFile)
    $dir = Split-Path -Parent $ArchiveFile
    $name = Split-Path -Leaf $ArchiveFile
    $listing = & docker run --rm -v "${dir}:/to:ro" $HelperImage sh -c "tar tzf /to/${name}"
    if ($LASTEXITCODE -ne 0) {
        throw "archive '$ArchiveFile' is not a readable tar.gz"
    }
    $entries = @($listing | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    if ($entries.Count -eq 0) {
        throw "archive '$ArchiveFile' has no entries"
    }
    return $entries.Count
}

function Assert-DumpReadable {
    param(
        [Parameter(Mandatory = $true)][string]$DumpFile,
        [Parameter(Mandatory = $true)][string]$PostgresContainerId
    )
    $stage = "/tmp/demo-snapshot-verify.dump"
    & docker cp $DumpFile "${PostgresContainerId}:${stage}"
    if ($LASTEXITCODE -ne 0) {
        throw "unable to stage '$DumpFile' into the postgres container"
    }
    $toc = & docker compose -f $composeFilePath exec -T $PostgresService pg_restore -l $stage
    $code = $LASTEXITCODE
    Invoke-Compose -Arguments @("exec", "-T", $PostgresService, "rm", "-f", $stage)
    if ($code -ne 0) {
        throw "pg_restore cannot read '$DumpFile' (not a valid custom-format dump)"
    }
    $entries = @($toc | Where-Object { $_ -match "^\d+;" })
    if ($entries.Count -eq 0) {
        throw "database dump '$DumpFile' has an empty table of contents"
    }
    return $entries.Count
}

# ---------------------------------------------------------------------------
# archive completeness
# ---------------------------------------------------------------------------

function Assert-ArchiveComplete {
    $required = @(
        @{ Path = $dbDumpPath;     Label = "database dump" },
        @{ Path = $uploadsTarPath; Label = "content-uploads volume archive" },
        @{ Path = $minioTarPath;   Label = "minio-data volume archive" },
        @{ Path = $manifestPath;   Label = "manifest" }
    )
    $problems = New-Object System.Collections.Generic.List[string]
    foreach ($item in $required) {
        if (-not (Test-Path $item.Path -PathType Leaf)) {
            $problems.Add("missing $($item.Label): $($item.Path)")
        } elseif ((Get-Item $item.Path).Length -le 0) {
            $problems.Add("empty $($item.Label): $($item.Path)")
        }
    }
    if (-not (Test-Path $demoAssetsDir -PathType Container)) {
        $problems.Add("missing demo-assets directory: $demoAssetsDir")
    } else {
        $demoFiles = @(Get-ChildItem -Path $demoAssetsDir -Recurse -File)
        if ($demoFiles.Count -eq 0) {
            $problems.Add("demo-assets directory is empty: $demoAssetsDir")
        } elseif (-not (Test-Path (Join-Path $demoAssetsDir "SOURCES.md"))) {
            $problems.Add("demo-assets licence manifest SOURCES.md is missing from $demoAssetsDir")
        }
    }
    if ($problems.Count -gt 0) {
        throw "snapshot archive is incomplete at '$archiveFull':`n  - " + ($problems -join "`n  - ") + "`nRun -Mode Save first, or point -ArchiveDir at a complete snapshot."
    }
    [void](Test-TarReadable -ArchiveFile $uploadsTarPath)
    [void](Test-TarReadable -ArchiveFile $minioTarPath)
}

# ---------------------------------------------------------------------------
# Save
# ---------------------------------------------------------------------------

function Save-Snapshot {
    Write-Host "== demo snapshot: SAVE =="
    Write-Host "archive    : $archiveFull"

    New-Item -ItemType Directory -Force -Path $dbDir | Out-Null
    New-Item -ItemType Directory -Force -Path $volumesDir | Out-Null

    Invoke-Compose -Arguments @("up", "-d", $PostgresService)
    Wait-ForServiceHealth -Services @($PostgresService) -TimeoutSeconds $HealthTimeoutSeconds

    $identity = Get-DatabaseIdentity
    $postgresId = Try-GetServiceContainerId -Service $PostgresService
    if (-not $postgresId) { throw "postgres container not found" }

    Write-Host "database   : $($identity.Database) (user $($identity.User))"

    # 1. database ----------------------------------------------------------
    $containerDump = "/tmp/demo-snapshot.dump"
    Invoke-Compose -Arguments @("exec", "-T", $PostgresService, "pg_dump", "-Fc", "-U", $identity.User, "-d", $identity.Database, "-f", $containerDump)
    & docker cp "${postgresId}:${containerDump}" $dbDumpPath
    if ($LASTEXITCODE -ne 0) {
        throw "failed to copy the database dump out of the postgres container"
    }
    Invoke-Compose -Arguments @("exec", "-T", $PostgresService, "rm", "-f", $containerDump)
    if (-not (Test-Path $dbDumpPath) -or (Get-Item $dbDumpPath).Length -le 0) {
        throw "database dump is empty: $dbDumpPath"
    }

    # 2. volumes -----------------------------------------------------------
    $uploadsVolume = Resolve-VolumeName -Service $ApiService -Destination $UploadsMount -VolumeKey $UploadsVolumeKey
    $minioVolume = Resolve-VolumeName -Service $MinioService -Destination $MinioMount -VolumeKey $MinioVolumeKey
    Write-Host "volume     : $uploadsVolume  -> /app/uploads"
    Write-Host "volume     : $minioVolume    -> /data"
    Save-VolumeTar -Volume $uploadsVolume -OutFile $uploadsTarPath
    Save-VolumeTar -Volume $minioVolume -OutFile $minioTarPath

    # 3. demo-assets host cache -------------------------------------------
    if (-not (Test-Path $repoDemoAssets -PathType Container)) {
        throw "demo-assets directory not found at $repoDemoAssets"
    }
    if (Test-Path $demoAssetsDir) { Remove-Item -Recurse -Force $demoAssetsDir }
    Copy-Item -Recurse -Force $repoDemoAssets $demoAssetsDir

    # 4. verification counts + manifest -----------------------------------
    $counts = Get-TableCounts -Tables $VerifyTables
    $manifest = [ordered]@{
        created_at    = (Get-Date).ToString("o")
        repo_root     = $repoRoot
        compose_file  = $composeFilePath
        database      = $identity.Database
        database_dump = "db/$dbDumpName"
        volumes       = [ordered]@{
            content_uploads = @{ volume = $uploadsVolume; archive = "volumes/content-uploads.tar.gz" }
            minio_data      = @{ volume = $minioVolume;   archive = "volumes/minio-data.tar.gz" }
        }
        demo_assets   = "demo-assets"
        verify_tables = $VerifyTables
        table_counts  = $counts
    }
    ($manifest | ConvertTo-Json -Depth 6) | Set-Content -Path $manifestPath -Encoding UTF8

    # 5. structural validation --------------------------------------------
    Assert-ArchiveComplete
    $tocEntries = Assert-DumpReadable -DumpFile $dbDumpPath -PostgresContainerId $postgresId

    # 6. report -----------------------------------------------------------
    Write-Host "database dump      : $dbDumpPath ($(Format-Size $dbDumpPath), $tocEntries TOC entries)"
    Write-Host "content-uploads    : $uploadsTarPath ($(Format-Size $uploadsTarPath))"
    Write-Host "minio-data         : $minioTarPath ($(Format-Size $minioTarPath))"
    Write-Host "demo-assets        : $demoAssetsDir ($(Format-Size $demoAssetsDir))"
    Write-Host "manifest           : $manifestPath"
    Write-Host "counts frozen      : $($counts | ConvertTo-Json -Compress)"
    Write-Host "total archive size : $(Format-Size $archiveFull)"
    Write-Host "snapshot saved     : $archiveFull"
}

# ---------------------------------------------------------------------------
# Restore
# ---------------------------------------------------------------------------

function Restore-Snapshot {
    Write-Host "== demo snapshot: RESTORE =="
    Write-Host "archive    : $archiveFull"

    if (-not (Test-Path $manifestPath -PathType Leaf)) {
        throw "no snapshot manifest at '$manifestPath'; run -Mode Save first (or point -ArchiveDir at an existing snapshot)."
    }
    Assert-ArchiveComplete

    Invoke-Compose -Arguments @("up", "-d", $PostgresService)
    Wait-ForServiceHealth -Services @($PostgresService) -TimeoutSeconds $HealthTimeoutSeconds
    $identity = Get-DatabaseIdentity
    $postgresId = Try-GetServiceContainerId -Service $PostgresService
    if (-not $postgresId) { throw "postgres container not found" }
    [void](Assert-DumpReadable -DumpFile $dbDumpPath -PostgresContainerId $postgresId)

    $manifest = Get-Content -Path $manifestPath -Raw | ConvertFrom-Json
    $expectedCounts = $manifest.table_counts
    Write-Host "snapshot   : taken $($manifest.created_at) from $($manifest.repo_root)"

    $uploadsVolume = Resolve-VolumeName -Service $ApiService -Destination $UploadsMount -VolumeKey $UploadsVolumeKey
    $minioVolume = Resolve-VolumeName -Service $MinioService -Destination $MinioMount -VolumeKey $MinioVolumeKey

    # 1. stop the application services; postgres stays up ---------------
    Write-Host "stopping application services (postgres stays up): $($StopOrder -join ' ')"
    Invoke-Compose -Arguments (@("stop") + $StopOrder)

    # 2. database ---------------------------------------------------------
    $containerDump = "/tmp/demo-snapshot-restore.dump"
    & docker cp $dbDumpPath "${postgresId}:${containerDump}"
    if ($LASTEXITCODE -ne 0) {
        throw "failed to stage the database dump into the postgres container"
    }
    Invoke-Compose -Arguments @("exec", "-T", $PostgresService, "pg_restore", "--clean", "--if-exists", "--no-owner", "-U", $identity.User, "-d", $identity.Database, $containerDump)
    Invoke-Compose -Arguments @("exec", "-T", $PostgresService, "rm", "-f", $containerDump)
    Write-Host "database   : restored $($identity.Database)"

    # 3. volumes ----------------------------------------------------------
    Restore-VolumeTar -Volume $uploadsVolume -InFile $uploadsTarPath
    Restore-VolumeTar -Volume $minioVolume -InFile $minioTarPath
    Write-Host "volumes    : restored $uploadsVolume and $minioVolume"

    # 4. demo-assets host cache -------------------------------------------
    if (Test-Path $repoDemoAssets) { Remove-Item -Recurse -Force $repoDemoAssets }
    Copy-Item -Recurse -Force $demoAssetsDir $repoDemoAssets
    Write-Host "demo-assets: restored $repoDemoAssets"

    # 5. bring everything back up -----------------------------------------
    Write-Host "starting application services..."
    Invoke-Compose -Arguments @("up", "-d")

    # 6. verify -----------------------------------------------------------
    Write-Host "verifying..."
    Wait-ForServiceHealth -Services $ExpectedServices -TimeoutSeconds $HealthTimeoutSeconds
    foreach ($service in $ExpectedServices) {
        Write-Host ("  healthy  {0,-20} {1}" -f $service, (Get-ServiceHealthState -Service $service))
    }
    Assert-ApiHealth
    Assert-DataReadback -Tables $VerifyTables -ExpectedCounts $expectedCounts

    Write-Host "restore verified: stack healthy, database readback matches the snapshot."
}

function Assert-ApiHealth {
    try {
        $response = Invoke-RestMethod -Uri $ApiHealthUrl -TimeoutSec 20
    } catch {
        throw "API health endpoint '$ApiHealthUrl' is not reachable: $($_.Exception.Message)"
    }
    if ($response.status -ne "ok" -or $response.database -ne "connected") {
        throw "API health check failed: expected status=ok/database=connected, got '$($response | ConvertTo-Json -Compress)'"
    }
    Write-Host "  health   content-api $ApiHealthUrl -> status=ok, database=connected"
}

# ---------------------------------------------------------------------------

switch ($Mode) {
    "Save" { Save-Snapshot }
    "Restore" { Restore-Snapshot }
}
