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
  turbopack: {
    root: workspaceRoot,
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
    ];
  },
};

export default nextConfig;
