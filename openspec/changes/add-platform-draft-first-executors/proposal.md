# add-platform-draft-first-executors

## Summary

Phase G changes the external publishing plan from "Xiaohongshu direct publish first" to "draft first, direct publish only by explicit account permission". The first implementation scope is Xiaohongshu and WeChat Official Account. Xiaohongshu supports `draft` and explicitly gated `direct`; WeChat Official Account targets draft-box write first.

Phase G+ extends the same change instead of splitting the work. It completes the backend-facing specification for DAM review collaboration, platform account login/verification tasks, executor capability discovery, and the frontend implementation handoff. The frontend is not changed in this phase; the new frontend spec is the contract for the next frontend implementer.

The change continues to reuse the Phase F foundation:

- `platform_accounts`
- `publishing_jobs`
- `TaskRun`
- `remote_refs.external_execution`
- `last_error`
- `/api/v1/publishing-executors/*`

## Business Goal

The product goal is to make public-platform delivery auditable before it is automatic. A successful draft write proves that Content can hand off a confirmed publishing job to a real platform account and produce reviewable evidence without immediately exposing the content publicly. Direct publishing is retained only for accounts that explicitly allow it, because browser automation is unstable and carries compliance risk.

The business chain is:

1. Content generates and reviews platform-ready content.
2. Content may submit the script/proposal snapshot to DAM review through a reserved interface and record the returned review task under `remote_refs.dam_review`.
3. DAM review results are consumed through a Content callback and are displayed as advisory review evidence; they do not automatically confirm the `publishing_job` or trigger the platform executor in this phase.
4. A confirmed `publishing_job` is submitted to the external executor control plane.
5. The worker writes a platform draft by default and records `draft_saved`.
6. A separate poll task checks whether the draft was manually or externally made public.
7. Only after a public URL or equivalent public article/note id is captured does the job become `completed`.
8. Content performance metrics are pulled only after `completed`, and are written under `remote_refs.actual_metrics.content_performance` without overwriting ROI fields.

## Current State

Phase F has landed the control-plane ledger and API skeleton. It can create external execution TaskRuns and store success/failure summaries. Phase G has now landed the fake worker loop for draft save, draft-to-public polling, and content performance pull, but the real platform worker remains gated by profile-based runtime configuration.

Phase G+ is still incomplete before this change:

- DAM review collaboration is only documented in DAM drafts and is not exposed through Content's current OpenAPI.
- platform account login/verification has the storage fields (`credential_meta`, `last_verified_at`, `last_error`) but no TaskRun-driven API.
- frontend pages do not yet have a detailed component contract for platform accounts, external execution state, DAM badge, evidence drawer, and content-performance drawer.
- executor capability discovery is absent, so the future frontend cannot safely decide which actions to show without hardcoding.

Phase G.1 extends the same change again to close the gap identified after the Phase G+ control plane landed:

- platform payload rendering is now required before task enqueue, so the worker receives platform-ready Xiaohongshu and WeChat Official Account payload summaries instead of reinterpreting raw `Creation` data;
- real worker mode must call OpenCLI / Wechatsync bridge / WeChat official API candidates only from the Content worker boundary, while fake runner remains for container acceptance;
- artifact manifests must be written under the executor artifact directory and referenced through existing `evidence_refs` / `debug_refs`, with credentials and raw secrets redacted;
- WeChat Official Account `direct` is no longer documented as browser-profile automation; it is an `api_token` official API candidate only, while browser-profile flow remains draft-first;
- true real-platform closure still requires controlled profile credentials and manual approval to run public direct publish tests.

## Scope

In scope:

- document the draft-first goal and current status;
- add the Phase G+ backend spec for DAM review reservation, platform account task APIs, and executor capabilities;
- add the detailed frontend spec document for future `/settings` and `/content/publish` component work without modifying frontend code in this phase;
- add `publish.external.publish.poll`;
- keep `draft_saved`, `completed`, `manual_required`, and `failed` as the external execution status vocabulary;
- require stable draft id for `draft_saved` and public id or URL for `completed`;
- gate direct publish on explicit account `allowed_modes`;
- provide a fake runner for container/test acceptance and keep real browser execution behind worker configuration;
- add worker container wiring under `docker/content`.
- store DAM review references in `remote_refs.dam_review` without adding columns or changing ORM mappings.
- add platform payload snapshots to executor task params and keep them independent from frontend implementation;
- add a real worker runner boundary for OpenCLI, Wechatsync bridge, WeChat Official Account API-token direct candidate, artifact manifest generation, and Xiaohongshu metrics pull.

Out of scope:

- no `/api/v1/content/*` migration;
- no new DAM backend;
- no Oransim changes;
- no frontend code modification in Phase G+;
- no new frontend publishing workspace or second publish UI;
- no DAM backend implementation;
- no frontend code modification in Phase G.1;
- no automatic browser-profile public publish click for WeChat Official Account.
