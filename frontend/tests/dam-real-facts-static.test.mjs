import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const read = (path) => readFileSync(new URL(`../${path}`, import.meta.url), "utf8");

const videosPage = read("src/app/(dashboard)/dam/videos/page.tsx");
const damPage = read("src/app/(dashboard)/dam/page.tsx");
const auditsPage = read("src/app/(dashboard)/dam/audits/page.tsx");
const scriptsPage = read("src/app/(dashboard)/dam/scripts/page.tsx");
const damApi = read("src/lib/api/dam.ts");

test("DAM video surfaces never claim frames or streaming the backend does not provide", () => {
  for (const source of [videosPage, damPage]) {
    // "AI 抽帧精细截图（4 帧已就绪）" and "系统节流：流媒体在线预览已被限制"
    // were copy for capabilities that do not exist: no frame-extraction
    // endpoint and no HLS/streaming route are mounted.
    assert.doesNotMatch(source, /抽帧精细截图/);
    assert.doesNotMatch(source, /帧已就绪/);
    assert.doesNotMatch(source, /系统节流/);
    assert.doesNotMatch(source, /下载原 4K 成片/);
  }
  assert.doesNotMatch(videosPage, /仅展示封面图/);
  assert.doesNotMatch(damPage, /仅展示封面图/);
  // The preview control now plays the real short-lived access URL, so the
  // hardcoded "streaming unavailable" modal must not come back.
  assert.doesNotMatch(videosPage + damPage, /流媒体在线预览不可用/);
});

test("DAM media/video surfaces never render identity or preview fields the contract omits", () => {
  // Neither DamMediaProjection nor DamFinishedVideoProjection exposes
  // uploaded_by / thumbnail_url; the pages used to hardcode "—" and "".
  for (const source of [videosPage, damPage]) {
    assert.doesNotMatch(source, /uploadedBy: "—"/);
    assert.doesNotMatch(source, /thumbnail: ""/);
  }
  assert.doesNotMatch(videosPage, /uploadedBy: "shiwen"/);
  // The uploader is bound server-side from the signed actor, so no form field.
  assert.doesNotMatch(videosPage, /id="video-uploader"/);
});

test("DAM media detail reports an absent frame set instead of inventing one", () => {
  // Frame extraction stays unimplemented (get_video_snapshot_url returns None).
  // The frame copy must therefore not be carried by a preview control any more:
  // previews play the real short-lived access URL instead.
  assert.doesNotMatch(damPage, /当前资源未提供可用抽帧。/);
  for (const source of [damPage, videosPage]) {
    assert.doesNotMatch(source, /抽帧截图/);
    assert.doesNotMatch(source, /预览头图抽帧/);
    assert.doesNotMatch(source, /流媒体帧浏览/);
  }
});

test("DAM audit queue routes finished-video reviews to a real tab and detail branch", () => {
  // review_tasks carry target_type="finished_video"; the queue used to drop
  // them into the media branch, so an approver could not see the video task.
  assert.match(auditsPage, /"script"\s*\|\s*"proposal"\s*\|\s*"media"\s*\|\s*"finished_video"/);
  assert.match(auditsPage, /id:\s*"finished_video"/);
  assert.match(auditsPage, /damService\.getVideoPreviewUrl\(workspaceId, item\.target_id\)/);
  assert.match(auditsPage, /<video/);
  assert.match(auditsPage, /成片审批/);
  assert.match(
    auditsPage,
    /selectedAudit\.type === "media" \|\| selectedAudit\.type === "finished_video"/
  );
});

test("DAM script list renders only fields the local-script projection provides", () => {
  // A single projector owns the backend->row mapping, so the initial load and
  // every reload cannot disagree about which fields are real.
  assert.match(scriptsPage, /const mapScript = \(script: DamScript\): ScriptItem => \(\{/);
  assert.match(scriptsPage, /response\.data\.map\(mapScript\)/);
  // DAM ScriptResponse carries no `metadata`, so reading it produced four
  // permanently empty columns and a dead filter. Nothing may read it again.
  assert.doesNotMatch(scriptsPage, /script\.metadata\?\./);
  assert.doesNotMatch(scriptsPage, /script\.created_by/);
});

test("DAM script reload keeps the same projection as the initial load", () => {
  // reloadScripts used to hardcode shootingDate:"" / shootingStatus:"pending"
  // / tags:[] / associatedMediaCount:0, silently discarding real values after
  // any create/approve/delete.
  const reload = scriptsPage.slice(scriptsPage.indexOf("const reloadScripts"));
  const body = reload.slice(0, reload.indexOf("};"));
  assert.doesNotMatch(body, /shootingDate:\s*""/);
  assert.doesNotMatch(body, /shootingStatus:\s*"pending"/);
  assert.doesNotMatch(body, /associatedMediaCount:\s*0/);
  assert.match(body, /mapScript/);
});

test("DAM script filters only offer values the backend actually returns", () => {
  assert.doesNotMatch(scriptsPage, /admin2/);
  assert.doesNotMatch(scriptsPage, /shiwen/);
  // The shooting-status and author dropdowns filtered on fields that never
  // arrive; they are gone rather than permanently inert.
  assert.doesNotMatch(scriptsPage, /shootingFilter/);
  assert.doesNotMatch(scriptsPage, /authorFilter/);
  assert.doesNotMatch(scriptsPage, /getShootingBadge/);
});

test("DAM tag surface is wired to the real proxy contract instead of a dead control", () => {
  // The detail drawer previously rendered a 添加标签 button with no onClick and
  // stated tags were read-only; the write path now exists end to end.
  assert.doesNotMatch(damPage, /不会在页面端生成或补写标签/);
  assert.match(damPage, /onClick=\{\(\) => \(tagPickerOpen \? setTagPickerOpen\(false\) : openTagPicker\(\)\)\}/);

  for (const call of [
    "damService.getTagDimensions(",
    "damService.saveMediaTags(",
    "damService.getMediaAiTags(",
    "damService.retryMediaAiTags(",
    "damService.createTagDimension(",
    "damService.deleteTagDimension(",
    "damService.createTagOption(",
    "damService.deleteTagOption(",
  ]) {
    assert.ok(damPage.includes(call), `dam page must call ${call}`);
  }

  // AI tagging state is shown from real fields, never inferred locally.
  assert.match(damPage, /aiTagStatusLabel\(aiTags\.status\)/);
  assert.match(damPage, /aiTags\.attempts/);
  assert.match(damPage, /aiTags\.error/);
});

test("DAM tag API helpers target the mounted proxy routes", () => {
  for (const path of [
    "/api/v1/dam-proxy/media/${mediaId}/tags",
    "/api/v1/dam-proxy/media/${mediaId}/ai-tags",
    "/api/v1/dam-proxy/media/${mediaId}/ai-tags/retry",
    "/api/v1/dam-proxy/tag-dimensions",
    "/api/v1/dam-proxy/tag-dimensions/${dimensionId}/options",
  ]) {
    assert.ok(damApi.includes(path), `dam api must target ${path}`);
  }
  // No helper may point at an upload route the Content proxy does not mount.
  assert.doesNotMatch(damApi, /dam-proxy\/media\/upload/);
});

test("DAM audit detail renders only snapshot keys the contract defines", () => {
  // DamReviewTaskProjection exposes no origin_actor_id, and
  // DamReviewSnapshotPayload has no target_audience / objectives, so those
  // reads produced UUIDs and blanks.
  assert.doesNotMatch(auditsPage, /task\.origin_actor_id/);
  assert.doesNotMatch(auditsPage, /snapshot_json\?\.target_audience/);
  assert.doesNotMatch(auditsPage, /snapshot_json\?\.objectives/);
  assert.doesNotMatch(auditsPage, /details\.scenes/);
  assert.doesNotMatch(auditsPage, /details\.duration/);
  assert.doesNotMatch(auditsPage, /details\.resolution/);
  assert.doesNotMatch(auditsPage, /details\.associatedScript/);
  // The origin domain flows from the contract, so a fabricated fallback is a lie.
  assert.doesNotMatch(auditsPage, /sourceDomain \|\| "dam"/);
});

test("DAM audit download resolves through the signed proxy instead of a dead toast", () => {
  // The finished-video and media downloads are mounted on the Content proxy;
  // the buttons used to only toast while claiming the channel was ready.
  assert.doesNotMatch(auditsPage, /成片下载通道已就绪/);
  assert.doesNotMatch(auditsPage, /附件下载需通过当前合同授权/);
  // The endpoint is picked by the one shared decision module, so the same
  // object downloads from the same endpoint on `/dam`, `/dam/videos` and here.
  assert.match(auditsPage, /import \{ openDamDownload, resolveDamDownloadUrl \} from "@\/lib\/dam-download"/);
  assert.match(auditsPage, /resolveDamDownloadUrl\(workspaceId, item\.target_type, item\.target_id\)/);
});

test("20261027 script extraction asks before replacing existing content", () => {
  assert.match(scriptsPage, /当前脚本正文已有内容，确认用文件提取结果替换吗/);
  assert.match(scriptsPage, /window\.confirm/);
});

test("20261027 document cards expose an honest download-only preview state", () => {
  assert.match(damPage, /文档暂不支持在线预览，请下载查看/);
  assert.match(damPage, /file\.type === "document"/);
});

test("20261027 DAM projection preserves relative paths for nested navigation", () => {
  assert.match(damApi, /relative_path: string/);
  assert.match(damPage, /media\.relative_path/);
  assert.match(damPage, /relativeDirectory/);
});

test("20261027 DAM preview loads lazily and separates original representation", () => {
  assert.doesNotMatch(damPage, /Promise\.all\(nextFiles\.filter\(\(file\) => file\.type === "image"/);
  assert.match(damPage, /requestMediaPreview/);
  assert.match(damPage, /getMediaPreviewUrl\(workspaceId, file\.id, "original"\)/);
  assert.match(damApi, /representation: "thumbnail" \| "original"/);
});
