FROM node:22.19-alpine AS dependencies

WORKDIR /app
ENV CI=true \
    COREPACK_DEFAULT_TO_LATEST=0 \
    COREPACK_HOME=/root/.cache/node/corepack

COPY package.json pnpm-lock.yaml ./
RUN --mount=type=cache,id=content-frontend-corepack,target=/root/.cache/node/corepack \
    --mount=type=cache,id=content-frontend-pnpm,target=/root/.local/share/pnpm/store \
    corepack enable && pnpm install --frozen-lockfile --ignore-scripts

FROM dependencies AS builder

COPY . .
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    CONTENT_API_INTERNAL_URL=http://content-api:8001 \
    NEXT_PUBLIC_CONTENT_API_URL=""
RUN pnpm build

FROM node:22.19-alpine AS runner

RUN addgroup --system --gid 1001 nodejs && adduser --system --uid 1001 nextjs

WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    CONTENT_API_INTERNAL_URL=http://content-api:8001 \
    NEXT_PUBLIC_CONTENT_API_URL=""

COPY --from=builder /app/package.json ./package.json
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/public ./public
# `next start` re-reads the config at runtime. Without this file it falls back
# to schema defaults, so any runtime-consumed option silently reverts -- measured
# with `experimental.proxyTimeout`: the value was present in the build output
# (300000) yet read as `undefined` at runtime, making the proxy fall back to its
# 30s default and cut long requests with ECONNRESET.
COPY --from=builder /app/next.config.ts ./next.config.ts
RUN chown -R nextjs:nodejs /app
USER nextjs

EXPOSE 3000
CMD ["./node_modules/.bin/next", "start", "-H", "0.0.0.0", "-p", "3000"]
