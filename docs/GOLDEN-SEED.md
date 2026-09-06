# Golden Seed

Golden Seed creates and verifies the private Content acceptance dataset. The
implementation is intentionally credential-free in Git; provider material is
read only from `/golden-secrets/providers.env`.

## Required private variables

```dotenv
GOLDEN_SEED_CODEX_API_KEY=...
GOLDEN_SEED_CODEX_BASE_URL=https://api.openai.com/v1
GOLDEN_SEED_CODEX_MODEL=...
GOLDEN_SEED_IMAGE_PROVIDER=...
GOLDEN_SEED_IMAGE_API_KEY=...
GOLDEN_SEED_IMAGE_BASE_URL=...
GOLDEN_SEED_IMAGE_MODEL=...
GOLDEN_SEED_ACCOUNT_PASSWORD=...
```

Create `golden-secrets/providers.env` locally, keep it out of Git, and start
the stack so the Content container receives it read-only.

## Commands

```powershell
docker compose up -d --build
docker compose exec content-api python -m app.scripts.golden_seed build
docker compose exec content-api python -m app.scripts.golden_seed curate --apply
docker compose exec content-api python -m app.scripts.golden_seed provision
docker compose exec content-api python -m app.scripts.golden_seed verify
docker compose exec content-api python -m app.scripts.golden_seed verify-network
```

`build` is the handover-compatible alias for `curate --apply`; it is destructive
to the current Content acceptance graph and must only be run against the
intended local database. `provision` updates the
provider plane after the two-workspace graph exists. `verify` checks the
workspace/user/role matrix, provider authorizations, business graph parity,
and absence of historical task runs.

The repository does not contain private provider credentials, so network
verification and a real database import remain operator actions. The image
adapter and endpoint are selected from the injected image-provider settings;
the seed script does not encode a vendor name, URL, model, or status code.
The default runtime budget is 180 polls at 2 seconds (10 minutes), with up to
3 transient status-read retries per poll. A task that has a remote id but has
not returned an image remains `processing` and is shown as “生成中”.
