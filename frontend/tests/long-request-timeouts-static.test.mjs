import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = path.resolve(import.meta.dirname, "..");
const repoRoot = path.resolve(root, "..");

const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

// The shared client defaults to a 15s timeout (frontend/src/lib/request/core.ts).
// Server-side LLM/image work legitimately runs far longer — one knowledge
// inference measured 25s to 172s across runs on the same model, and one async
// image job ~50s — and an aborted request cancels the handler, so the rows are
// never persisted. Every
// synchronous (non-streaming) AI call site must therefore carry an explicit
// budget. This guards the regression where a call site silently inherits 15s.
// Each ``marker`` is a path fragment from the request URL — unique in the file,
// unlike a bare method name such as ``refine`` which also matches the
// ``refinement`` field in the request interface.
const LONG_CALL_SITES = [
  { file: "frontend/src/lib/api/offers.ts", marker: "/offers/${offerId}/infer-knowledge", minMs: 300000 },
  { file: "frontend/src/lib/api/offers.ts", marker: "/ai/infer-offer-knowledge", minMs: 300000 },
  { file: "frontend/src/lib/api/image-generation.ts", marker: "/image-jobs/brief", minMs: 300000 },
  { file: "frontend/src/lib/api/image-generation.ts", marker: "/image-jobs/${jobId}/refine", minMs: 300000 },
  { file: "frontend/src/lib/api/creations.ts", marker: "/regenerate-broll-plan", minMs: 300000 },
];

test("client default timeout is shorter than real AI work", () => {
  const core = read("frontend/src/lib/request/core.ts");
  assert.match(core, /timeout:\s*15000/, "the shared client default is 15s");
});

test("every synchronous AI call site overrides the 15s default", () => {
  for (const { file, marker, minMs } of LONG_CALL_SITES) {
    const source = read(file);
    // Locate the request whose URL literal contains the marker, then take just
    // its own statement: from the enclosing ``contentApi.`` up to the ``;`` that
    // ends it. Splitting on ``;`` alone is not enough — a neighbouring call site
    // with a timeout would leak in and mask a missing one.
    const markerIndex = source.indexOf(marker);
    assert.ok(markerIndex >= 0, `${file}: expected a call containing ${marker}`);
    // Scope to this object member only. Members are separated by a newline
    // followed by exactly two spaces, so walk back to the property this marker
    // belongs to and forward to the next property. Bounding at the next ``;``
    // is wrong: these are object literals, so a ``;`` can sit many members
    // later and would sweep a neighbouring call's timeout into scope, masking a
    // removed one (verified against an injected regression).
    const prevBoundary = source.lastIndexOf("\n  ", markerIndex);
    const memberStart = prevBoundary === -1 ? 0 : prevBoundary;
    const nextBoundary = source.indexOf("\n  ", markerIndex);
    const statement = source.slice(memberStart, nextBoundary === -1 ? undefined : nextBoundary);
    // The marker is a request-path fragment, which only appears inside a
    // ``contentApi``/``damApi`` call, so no separate assertion on the client is
    // needed (and one would be brittle: comments can sit between them).
    const match = statement.match(/timeout:\s*(\d+)/);
    assert.ok(
      match,
      `${file}: the call containing ${marker} must set an explicit timeout, ` +
        "otherwise it inherits the 15s default and aborts a still-running job",
    );
    assert.ok(
      Number(match[1]) >= minMs,
      `${file}: timeout for ${marker} is ${match[1]}ms, expected at least ${minMs}ms`,
    );
  }
});
