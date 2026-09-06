$ErrorActionPreference = 'Stop'
$goldenPassword = (docker run --rm -v content_feat_submit_adapters_goldenseed_secrets:/seed:ro alpine:3.20 sh -c 'sed -n s/^GOLDEN_SEED_ACCOUNT_PASSWORD=//p /seed/providers.env').Trim()
$env:GOLDEN_SEED_ADMIN_EMAIL = 'golden.super-admin@golden.internal'
$env:ACCEPTANCE_EMAIL = $env:GOLDEN_SEED_ADMIN_EMAIL
$env:ACCEPTANCE_PASSWORD = $goldenPassword
Write-Output ("acceptance_email=" + $env:ACCEPTANCE_EMAIL + " password_set=" + [bool]$env:ACCEPTANCE_PASSWORD)
Push-Location (Join-Path $PSScriptRoot '..\frontend')
try {
  pnpm exec playwright test tests/settings-oransim-runtime-routing-acceptance.spec.ts --config=tests/playwright.config.ts --project=chromium --workers=1
  exit $LASTEXITCODE
} finally {
  Pop-Location
  Remove-Variable goldenPassword -ErrorAction SilentlyContinue
}
