import assert from "node:assert/strict";
import test from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
const moduleUrl = new URL("../src/lib/publish-manual-metrics.ts", import.meta.url).href;
const {
  manualSourceReferenceError,
  normalizeSourceReference,
  resolveCatalogIdentity,
} = await import(moduleUrl);
const componentUrl = new URL(
  "../src/app/(dashboard)/content/publish/_components/manual-metric-fields.ts",
  import.meta.url,
).href;
const { ManualMetricFields } = await import(componentUrl);

const identities = [
  ["blog", "blog", null],
  ["discord", "discord", null],
  ["douyin", "douyin", null],
  ["instagram_carousel", "instagram", null],
  ["linkedin", "linkedin", null],
  ["reddit", "reddit", null],
  ["substack", "substack", null],
  ["tiktok", "tiktok", null],
  ["wechat_gzh", "wechat_official_account", "wechat_official_account"],
  ["wechat_video", "wechat_channels", "wechat_channels"],
  ["x_twitter", "x", null],
  ["xiaohongshu", "xiaohongshu", "xiaohongshu"],
  ["youtube_shorts", "youtube", null],
].map(([shipped_label, canonical_platform, executor_alias]) => ({
  shipped_label,
  canonical_platform,
  executor_alias,
}));

test("publish behavior resolves all 13 catalog identities from shipped labels", () => {
  assert.equal(identities.length, 13);
  for (const entry of identities) {
    assert.equal(resolveCatalogIdentity(identities, [entry.shipped_label]), entry);
    assert.equal(resolveCatalogIdentity(identities, [entry.canonical_platform]), entry);
  }
  assert.equal(resolveCatalogIdentity(identities, ["not-shipped"]), null);
});

test("publish behavior resolves executor aliases without a page-local alias table", () => {
  assert.equal(
    resolveCatalogIdentity(identities, ["wechat_official_account"])?.shipped_label,
    "wechat_gzh",
  );
  assert.equal(
    resolveCatalogIdentity(identities, ["wechat_channels"])?.shipped_label,
    "wechat_video",
  );
});

test("publish behavior rejects private URL source references before API submission", () => {
  for (const value of [
    "https://creator.example.com/private/dashboard?token=secret",
    "//creator.example.xyz/private/dashboard",
    "http://localhost:18081/private/dashboard",
    "http://127.0.0.1:18001/private/dashboard",
    "http://[::1]:8000/private/dashboard",
    "file://C:/private/evidence.png",
    "C:\\private\\evidence.png",
    "/private/dashboard",
    "www.example.com/private",
    "creator.example.cn/dashboard",
    "creator.example.xyz/dashboard",
  ]) {
    assert.match(manualSourceReferenceError(value), /不能包含私有后台链接/);
  }
  assert.equal(
    manualSourceReferenceError("公众号后台图文分析，2026-07-17 人工读取"),
    null,
  );
  assert.equal(
    normalizeSourceReference("  公众号后台  \n  人工读取  "),
    "公众号后台 人工读取",
  );
});

test("manual metrics component renders required, unavailable, and provisional behavior", () => {
  const fields = [
    {
      key: "reading_users",
      label: "阅读人数",
      synonyms: [],
      value_type: "count",
      unit: "count",
      requiredness: "required_when_visible",
      mapping_target: "content_performance.reading_users",
      source_url: "https://developers.weixin.qq.com",
      source_date: "2026-07-17",
      confidence: "verified",
    },
    {
      key: "creator_views",
      label: "创作者浏览量",
      synonyms: [],
      value_type: "count",
      unit: "count",
      requiredness: "provisional",
      mapping_target: null,
      source_url: "",
      source_date: "2026-07-17",
      confidence: "provisional",
    },
  ];
  const markup = renderToStaticMarkup(createElement(ManualMetricFields, {
    fields,
    values: { reading_users: "0", creator_views: "123" },
    unavailable: { reading_users: true },
    unitLabel: () => "次",
    labelForField: (field) => field.label,
    onValueChange: () => {},
    onUnavailableChange: () => {},
  }));

  assert.match(markup, /data-metric-key="reading_users"/);
  assert.match(markup, /必填/);
  assert.match(markup, /平台未提供/);
  assert.match(markup, /data-metric-key="creator_views"/);
  assert.match(markup, /待验证/);
  assert.equal((markup.match(/disabled=""/g) ?? []).length, 2);
  assert.equal((markup.match(/平台未提供/g) ?? []).length, 1);
});
