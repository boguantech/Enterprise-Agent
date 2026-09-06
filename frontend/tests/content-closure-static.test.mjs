import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");
const exists = (relativePath) => fs.existsSync(path.join(repoRoot, relativePath));

test("content creation center is wired to real creations and publish queue APIs", () => {
  const source = read("frontend/src/app/(dashboard)/content/page.tsx");

  assert.match(source, /useSWR/, "creation center must load server state with SWR");
  assert.match(source, /creationsApi\.list/, "creation center must read real Creation history");
  assert.match(source, /creationsApi\.delete/, "delete must call the backend");
  assert.match(source, /creationsApi\.createReviewBatch|creationsApi\.update/, "review action must call the backend");
  assert.match(source, /publishingJobsApi\.list|publishApi\./, "queue tab must read real publish state");
  assert.match(source, /function getSourceLabel/, "creation center must map unknown source apps to business copy");
  assert.doesNotMatch(source, /sourceAppLabel\[source\] \|\| source/, "source filters must not leak raw source_app values");
  assert.doesNotMatch(source, /label:\s*creation\.status/, "creation status badges must not leak raw backend status values");
  assert.match(source, /lg:grid-cols-\[320px_minmax\(0,1fr\)\]/, "creation center should use the shared control-rail plus result-area layout");
  assert.match(source, /创作概览/, "creation center should expose a compact operational overview");
  assert.match(source, /审核队列/, "creation center should keep the real review queue context visible on the creation list view");
  assert.match(source, /setActionMessage\("创作内容已送去确认/, "review action must show success feedback");
  assert.match(source, /setActionMessage\("创作内容已删除/, "delete action must show success feedback");
  assert.doesNotMatch(source, /mockCreations|mockQueue|Mock Data|模拟成功/, "creation center must not keep inline mocks");
  assert.doesNotMatch(source, /Request failed|status code|Internal Server Error|视频排除/, "creation center must keep technical and scope-control copy out of the page");
});

test("mobile dashboard sidebar closes fully without leaving a visual sliver", () => {
  const layout = read("frontend/src/app/(dashboard)/layout.tsx");

  assert.match(layout, /w-64 -translate-x-full md:w-20 md:translate-x-0/, "closed mobile sidebar should translate a real sidebar width off-canvas");
  assert.doesNotMatch(layout, /w-0 -translate-x-full md:w-20 md:translate-x-0/, "closed mobile sidebar must not combine zero width with translate-x-full");
});

test("migration tool supports dry-run, apply, summaries, uploads, providers without committed secrets", () => {
  const scriptPath = "scripts/migrate_openlucid_dev_to_content.py";
  assert.equal(exists(scriptPath), true, "migration script should exist");

  const source = read(scriptPath);
  for (const flag of ["--dry-run", "--apply", "--summary-json", "--source-pg-container", "--target-pg-container", "--source-uploads"]) {
    assert.match(source, new RegExp(flag), `migration script should expose ${flag}`);
  }
  for (const table of [
    "users",
    "workspaces",
    "account_quota_policies",
    "offers",
    "knowledge_items",
    "assets",
    "brandkits",
    "strategy_units",
    "topic_plans",
    "creations",
    "publishing_channels",
    "publishing_jobs",
    "workspace_feishu_configs",
    "workspace_kol_relations",
  ]) {
    assert.match(source, new RegExp(`"${table}"`), `migration script should include ${table}`);
  }
  assert.match(source, /SECRET_TABLES|SENSITIVE|provider_secrets/i, "script must explicitly protect provider secrets");
  assert.match(source, /docker", "exec", "-u", "0"/, "uploads cleanup must run as root inside the API container");
  assert.match(source, /chown -R openlucid:openlucid \/app\/uploads/, "uploads sync must restore runtime ownership after docker cp");
  assert.match(source, /ACCEPTANCE_PASSWORD_HASH/, "script must seed the acceptance login when the target DB is empty");
  assert.match(source, /Acceptance123!/, "script must document which password the seeded acceptance hash belongs to");
  assert.doesNotMatch(source, /sk-[A-Za-z0-9_-]{12,}|AIza[0-9A-Za-z_-]{20,}/, "script must not contain committed provider keys");
});

test("current browser acceptance baseline uses the isolated worktree content stack", () => {
  const migration = read("scripts/migrate_openlucid_dev_to_content.py");
  const handover = read("docs/Content/00-AGENT-HANDOVER.md");
  const apiContract = read("docs/Content/07-API契约.md");
  const coverage = read("docs/Content/08-功能清单与覆盖核对.md");
  const acceptance = read("docs/playbook/browser-click-acceptance.md");
  const replaySpec = read("frontend/tests/content-reachable-acceptance.spec.ts");

  assert.match(migration, /default="content-postgres-1"/, "migration default target DB container must be default content stack");
  assert.match(migration, /default="content-api-1"/, "migration default target API container must be default content stack");
  assert.doesNotMatch(migration, /default="content_acceptance-/, "migration defaults must not target content_acceptance");

  assert.match(apiContract, /127\.0\.0\.1:18001/, "API contract should record the current worktree API baseline");
  assert.match(apiContract, /127\.0\.0\.1:55443/, "API contract should record the current worktree database baseline");
  assert.match(acceptance, /127\.0\.0\.1:18001/, "acceptance playbook should record this isolated worktree API port");
  assert.match(acceptance, /127\.0\.0\.1:55443/, "acceptance playbook should record this isolated worktree database port");
  assert.match(acceptance, /127\.0\.0\.1:18081/, "acceptance playbook should record this isolated worktree gateway port");
  assert.match(acceptance, /127\.0\.0\.1:3005/, "acceptance playbook should retain the browser frontend port");
  for (const [name, source] of [["handover", handover], ["coverage", coverage], ["acceptance", acceptance]]) {
    assert.doesNotMatch(source, /当前[^。\n]*content_acceptance|最新[^。\n]*content_acceptance|本轮[^。\n]*content_acceptance/, `${name} must not describe content_acceptance as current`);
  }

  assert.match(acceptance, /Content 可达全量真实浏览器验收（2026-06-04 补充）/, "acceptance matrix must include the full reachable Content section");
  assert.match(acceptance, /检查项 \| 角色 \| 结果 \| 备注/, "acceptance matrix must keep the fixed table header");
  assert.match(replaySpec, /ACCEPTANCE_BASE_URL/, "replay spec must allow base URL override");
  assert.match(replaySpec, /http:\/\/127\.0\.0\.1:3005/, "replay spec must default to the production Next acceptance port");
  assert.match(replaySpec, /acceptance-admin@example\.com/, "replay spec must default to the real acceptance account");
});

test("knowledge page keeps write controls before qa and list on mobile", () => {
  const page = read("frontend/src/app/(dashboard)/content/knowledge/page.tsx");
  const writeControls = page.indexOf('className="order-1 xl:order-1"');
  const qaAndList = page.indexOf('className="order-2 xl:order-2"');

  assert.ok(writeControls >= 0, "knowledge write controls must be first on mobile");
  assert.ok(qaAndList > writeControls, "knowledge qa/list column should follow write controls on mobile");
});
