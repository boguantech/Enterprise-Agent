import type { NextConfig } from "next";
import { existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const projectRoot = dirname(fileURLToPath(import.meta.url));
const parentRoot = resolve(projectRoot, "..");
const workspaceRoot = existsSync(resolve(parentRoot, "pnpm-workspace.yaml"))
  ? parentRoot
  : projectRoot;

const nextConfig: NextConfig = {
  allowedDevOrigins: ["127.0.0.1", "localhost"],
  // `next start` gzips responses by default. Compression has to buffer a whole
  // response body before it can emit the first byte, which destroys every
  // server-sent-event surface behind this origin: measured on the acceptance
  // stack, `POST /api/v1/apps/topic-studio/run/stream` through this proxy
  // answered `Content-Encoding: gzip` with 6 chunks whose first arrived at
  // 13.5s of a 14.0s stream, while the same call straight to content-api
  // answered uncompressed with 746 chunks starting at 32ms. The product's
  // "thinking" panels (选题/图文/脚本, 知识问答, AI 助手) only exist if those
  // events arrive incrementally, so streaming wins over transfer size here.
  compress: false,
  turbopack: {
    root: workspaceRoot,
  },
  experimental: {
    proxyClientMaxBodySize: "30mb",
    // The rewrite proxy defaults to a 30s cutoff. `POST /api/v1/image-jobs/brief`
    // legitimately runs longer: measured 201 in 71.5s when the API is called
    // directly, but 500 at 30.08s through this origin with `ECONNRESET` in the
    // server log. The product keeps synchronous long-request semantics, so the
    // proxy budget has to cover the slowest real path rather than cut it short.
    // (`proxyTimeout` lives under `experimental` in Next 16 — it is declared on
    // ExperimentalConfig, not on the top-level NextConfig.)
    proxyTimeout: 300_000,
  },
  async redirects() {
    return [
      { source: "/content/topic", destination: "/content/studio?step=1", permanent: false },
      { source: "/content/article", destination: "/content/studio?step=2", permanent: false },
      { source: "/content/script", destination: "/content/studio?step=3", permanent: false },
    ];
  },
  async rewrites() {
    const contentApi = (
      process.env.CONTENT_API_INTERNAL_URL ||
      process.env.NEXT_PUBLIC_CONTENT_API_URL ||
      "http://localhost:8001"
    ).trim();
    return [
      {
        source: "/api/:path*",
        destination: `${contentApi}/api/:path*`,
      },
      {
        source: "/health/:path*",
        destination: `${contentApi}/health/:path*`,
      },
      {
        // Generated assets (images, covers, composited video) are emitted as
        // relative `/uploads/...` URLs and served by content-api's StaticFiles
        // mount. The split frontend/API compose has no nginx in front, so
        // without this the browser entry point answers 404 for every generated
        // asset while the API answers 200 — a preview that can never load.
        source: "/uploads/:path*",
        destination: `${contentApi}/uploads/:path*`,
      },
      {
        // The MCP Streamable HTTP endpoint is mounted at the API root as
        // `/mcp`, not under `/api/v1`. Same-origin tool access therefore needs
        // its own rewrite; the acceptance card treats an unexposed `/mcp` as
        // blocked rather than verified.
        source: "/mcp/:path*",
        destination: `${contentApi}/mcp/:path*`,
      },
      {
        source: "/mcp",
        destination: `${contentApi}/mcp`,
      },
    ];
  },
};

export default nextConfig;
