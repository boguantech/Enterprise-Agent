# Assistant PI / Memory migration runbook

1. Apply the expand migration (`assistant1_pi_memory_expand`) with the API stopped or in maintenance mode. Existing `memory_entries` rows are `legacy` and are not injected.
2. Deploy the Python API and Node PI runtime. Do not announce readiness while legacy data or unscoped tokens remain.
3. After confirming the exact Compose/PostgreSQL target, run `python -m app.cli cleanup-assistant-pi-legacy --confirm-legacy-cleanup`. The command prints only counts, deletes no Workspace/Offer/Knowledge/Creation/ImageJob/TaskRun rows, and is not part of startup.
4. Re-issue scoped MCP tokens with Workspace and tool profiles. Old tokens without scope remain rejected.
5. Run the contract migration (`assistant2_pi_memory_contract`). It aborts if `assistant_memories` is non-empty; after it succeeds the old table/index/ORM registration is not recoverable.

This sequence is intentionally destructive after step 3. Backups and environment confirmation are operator responsibilities; no mock/stub or HTTP status is evidence of completion.

## 2026-08-12 current Compose execution

The operator explicitly authorized `content_feat_submit_adapters`. The expand migration was applied, then the explicit CLI deleted 12 legacy `assistant_memories` rows and 1 legacy `memory_entries` row (0 legacy MCP tokens). Target tables were reread as zero before `assistant2_pi_memory_contract`; the old table is now absent and Alembic head is the contract revision. A Workspace-scoped read token was re-issued through the existing Settings UI. Workspace, Offer, Knowledge, Creation, ImageJob and TaskRun counts were checked around the maintenance window; the only TaskRun movement was the already-existing scheduled Feishu poll.
