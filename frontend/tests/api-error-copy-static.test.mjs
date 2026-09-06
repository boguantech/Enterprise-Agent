import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const repoRoot = path.resolve(import.meta.dirname, "..", "..");
const httpSource = fs.readFileSync(path.join(repoRoot, "frontend/src/lib/api/http.ts"), "utf8");

test("API error copy maps timeout details to business-facing text", () => {
  assert.match(httpSource, /timeout\|.*exceeded|exceeded\|.*timeout/i, "timeout and exceeded errors must be recognized");
  assert.match(httpSource, /请求处理时间较长/, "timeout details must be replaced with business-facing copy");
});

test("API error copy maps publish job state conflicts to business-facing text", () => {
  assert.match(httpSource, /Only delivered|Only failed|Only confirmed|already confirmed|already rejected/i, "publish job state conflicts must be recognized");
  assert.match(httpSource, /当前任务状态不支持此操作/, "publish job conflicts must be replaced with business-facing copy");
});

test("API error copy reads nested backend business errors before axios status text", () => {
  assert.match(httpSource, /error\?:\s*\{/, "API error payload must include nested error shape");
  assert.match(httpSource, /data\?\.error\?\.message/, "nested backend business messages must be read before axios status text");
});

test("API error copy maps server status text to business-facing text", () => {
  assert.match(httpSource, /status code 5\\d\\d|Internal Server Error/i, "server status text must be recognized");
  assert.match(httpSource, /请求暂未完成/, "server status text must be replaced with business-facing copy");
});
