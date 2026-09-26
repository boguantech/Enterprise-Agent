<#
.SYNOPSIS
    Materialise the demo media cache from Wikimedia Commons.

.DESCRIPTION
    Stage 1 of the two-stage media design (decision D31):

      * this script  — explicit, one-off, network + licence documented
      * demo_seed.py — offline and idempotent, reads only this cache

    Keeping the network access here is what lets the seeder stay reproducible:
    a rebuild on an air-gapped machine restores the cache from the snapshot
    instead of re-downloading.

    File names are resolved through the Commons search API rather than being
    written down here — a guessed file title is a broken URL, and this repo does
    not guess external URLs.  Every resolved title and its licence is written to
    SOURCES.md so the provenance of each demo image is auditable.

.PARAMETER OutDir
    Cache directory. Defaults to <repo>/demo-assets (gitignored).

.PARAMETER Width
    Requested bitmap width. Commons renders a thumbnail server-side.

.EXAMPLE
    pwsh scripts/demo-assets-fetch.ps1
#>
[CmdletBinding()]
param(
    [string]$OutDir,
    [int]$Width = 1200
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

# ``$PSScriptRoot`` is not populated for every invocation form, so resolve the
# repo root defensively rather than relying on it in a parameter default.
if (-not $OutDir) {
    $repoRoot = if ($PSScriptRoot) { Split-Path -Parent $PSScriptRoot } else { (Get-Location).Path }
    $OutDir = Join-Path $repoRoot 'demo-assets'
}

# Search term -> local file name. The local name is what the seeder maps onto an
# asset row, so it must stay stable; the Commons title behind it is resolved at
# fetch time.
$Targets = [ordered]@{
    'salad bowl'          = 'salad-bowl.png'
    'cold brew coffee'    = 'cold-brew.png'
    'iced latte glass'    = 'iced-latte.png'
    'restaurant interior' = 'restaurant-interior.png'
    'office desk laptop'  = 'office-desk.png'
    'storefront street'   = 'storefront.png'
}

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$api = 'https://commons.wikimedia.org/w/api.php'
$manifest = @('# Demo media sources', '', 'Resolved via the Wikimedia Commons search API on demand.', '', '| local file | commons title | licence |', '|---|---|---|')

foreach ($term in $Targets.Keys) {
    $local = $Targets[$term]
    $dest = Join-Path $OutDir $local
    if (Test-Path $dest) {
        Write-Host "skip   $local (cached)"
        continue
    }

    $search = "${api}?action=query&format=json&list=search&srnamespace=6&srlimit=1&srsearch=" + [uri]::EscapeDataString($term)
    try {
        $res = Invoke-RestMethod -Uri $search -TimeoutSec 30
    } catch {
        Write-Warning "search failed for '$term': $($_.Exception.Message)"
        continue
    }
    $hit = $res.query.search | Select-Object -First 1
    if (-not $hit) {
        Write-Warning "no Commons file for '$term'"
        continue
    }

    $title = $hit.title                     # e.g. "File:Something.jpg"
    $plain = $title -replace '^File:', ''
    $url = 'https://commons.wikimedia.org/wiki/Special:FilePath/' + [uri]::EscapeDataString($plain) + "?width=$Width"
    try {
        Invoke-WebRequest -Uri $url -OutFile $dest -TimeoutSec 90 -MaximumRedirection 5
    } catch {
        Write-Warning "download failed for '$plain': $($_.Exception.Message)"
        continue
    }

    # Licence lookup: the imageinfo extmetadata carries the licence short name.
    $licence = 'see Commons file page'
    try {
        $info = Invoke-RestMethod -Uri ("${api}?action=query&format=json&prop=imageinfo&iiprop=extmetadata&titles=" + [uri]::EscapeDataString($title)) -TimeoutSec 30
        $page = $info.query.pages.PSObject.Properties.Value | Select-Object -First 1
        $meta = $page.imageinfo[0].extmetadata
        if ($meta.LicenseShortName.value) { $licence = $meta.LicenseShortName.value }
    } catch {
        Write-Warning "licence lookup failed for '$plain'"
    }

    $manifest += "| ``$local`` | $title | $licence |"
    Write-Host "fetched $local  <-  $title  [$licence]"
}

$manifest += ''
$manifest += 'Files are demo imagery only. They are not product assets and must not be'
$manifest += 'presented as brand-owned material.'
$manifest -join "`n" | Set-Content -Path (Join-Path $OutDir 'SOURCES.md') -Encoding UTF8

$count = @(Get-ChildItem -Path $OutDir -File | Where-Object { $_.Extension -match '^\.(png|jpg|jpeg)$' }).Count
Write-Host "cache: $OutDir  files=$count"
