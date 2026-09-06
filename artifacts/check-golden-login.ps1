$pw = docker run --rm -v content_feat_submit_adapters_goldenseed_secrets:/seed:ro alpine:3.20 sh -c "sed -n 's/^GOLDEN_SEED_ACCOUNT_PASSWORD=//p' /seed/providers.env"
$body = @{ email = 'golden.super-admin@golden.internal'; password = $pw } | ConvertTo-Json
$response = Invoke-WebRequest -UseBasicParsing -Method Post -Uri 'http://localhost:18001/api/v1/auth/signin' -ContentType 'application/json' -Body $body
Write-Output ("status={0} set-cookie={1} body={2}" -f $response.StatusCode, ($null -ne $response.Headers['Set-Cookie']), $response.Content)
$pw = $null
