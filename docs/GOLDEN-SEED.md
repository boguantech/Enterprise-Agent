# Golden Seed

Golden Seed creates and verifies the private Content acceptance dataset. The
implementation is intentionally credential-free in Git; provider material is
read only from `/golden-secrets/providers.env`.

## Required private variables

```dotenv
GOLDEN_SEED_TEXT_PROVIDER=...
GOLDEN_SEED_TEXT_API_KEY=...
GOLDEN_SEED_TEXT_BASE_URL=...
GOLDEN_SEED_TEXT_MODEL=...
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
workspace/user/role matrix across **both** domains, provider authorizations,
business graph parity, and absence of historical task runs.

There is no ETL step. `build` writes the DAM projection synchronously through
the same `resolve_dam_role` semantics the live account-creation path uses, so a
successful `build` means the DAM plane is already populated.

## Acceptance graph (seven identities, two domains)

Content and DAM are separately sellable domains; a Workspace is the tenant's
sales unit. The acceptance graph deliberately covers all three legal forms.

| # | identity | `content_role` | `dam_role` | form | source |
|---|---|---|---|---|---|
| 1 | `golden.super-admin@` | `super_admin` | `dam_admin` | cross-domain | default mapping |
| 2 | `golden.source-admin@` | `workspace_admin` | `dam_operator` | cross-domain | source Workspace override |
| 3 | `golden.source-user@` | `content_user` | `dam_downloader` | cross-domain | default mapping |
| 4 | `golden.clone-admin@` | `workspace_admin` | `dam_editor` | cross-domain | clone Workspace override |
| 5 | `golden.clone-user@` | `content_user` | `dam_copywriter` | cross-domain | clone Workspace override |
| 6 | `golden.content-only@` | `content_user` | — | pure Content | no DAM projection |
| 7 | `golden.dam-only@` | `none` | `dam_admin` | pure DAM | explicit role |

The default function maps `super_admin → dam_admin` and
`workspace_admin → dam_admin`, so #1 and #4 would collide; the two Workspaces
carry `workspace_domain_grants.role_overrides` to spread the five Content
identities across five distinct DAM roles. `dam_pending` must never appear in a
verified graph.

`verify` asserts: exactly two Workspaces and seven identities; Content roles
`1 super_admin + 2 workspace_admin + 3 content_user + 1 none`; one
`workspace_admin` and one cross-domain `content_user` per Workspace; six DAM
projections; zero `dam_pending`; and the pure-domain boundaries are mutually
exclusive (identity #6 absent from `dam.users`, identity #7 present).

The repository does not contain private provider credentials, so network
verification and a real database import remain operator actions. The image
adapter and endpoint are selected from the injected image-provider settings;
the seed script does not encode a vendor name, URL, model, or status code.
The default runtime budget is 180 polls at 2 seconds (10 minutes), with up to
3 transient status-read retries per poll. A task that has a remote id but has
not returned an image remains `processing` and is shown as “生成中”.
