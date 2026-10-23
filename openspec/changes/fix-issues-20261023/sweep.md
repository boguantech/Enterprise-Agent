# Same-pattern sweep

Commands executed with repository grep (equivalent rg commands below). This register is updated as each slice is read/implemented.

| Command | Hits | Disposition |
|---|---|---|
| `rg 'async def upload|await .*\.upload\(' apps/api/content/app` | assets.py, AssetService, MCP upload_asset_from_url; image/video adapters | Content asset service owns25MiB rule; HTTP bounded read and MCP transport budget align. Image reference/video provider temporary files are distinct contracts, unchanged. Existing content hashing is not added or repurposed. |
| `rg 'assetsApi.upload' frontend/src` | offer assets and studio reusable asset save | Common assetsApi precheck applies both; no page-specific duplicated check. |
| `rg 'setNamedColor|color.role === role' frontend/src` | brand edit picker/text use role lookup | Both will use color.id; font role lookup is separate fixed-role model, not duplicate custom colors. |
| `rg 'FileExtractDropzone' frontend/src` | offers create and knowledge import | Both must migrate together to multi-document results; no legacy onFile facade. |
| `rg 'MarkdownMessage|react-markdown' frontend/src` | assistant renderer and caller | Move renderer to shared content components; update assistant and knowledge references, no duplicate renderer. |
| `rg 'content_raw = title|_build_suggestions|infer_knowledge' apps/api/content/app` | ai API preview, inference service persistence, adapter, MCP caller | Pending full upstream/downstream schema unification; historical knowledge remains untouched. |

## Upload failure classes before tests

Exactly25MiB accepted;25MiB+1 rejected before persistence;10MiB+ valid payload must not truncate; transport size mismatch cannot create partial asset. UI oversize is a useful early message, service is authoritative for HTTP/MCP. No new queue or dependency.

## Verification policy

Tests through current production composition are preferred. Local Docker currently has no running containers (`docker ps` empty), so bring up isolated verification environment before claiming container/EgoLite acceptance. Production baseline remains unchanged until candidate deploy.
