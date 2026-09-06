# 统一内容中台

DAM 素材资产域 + Content 内容生产与分发域。

当前仓库的运行真值如下：

- **真实前端**：`frontend/`，Next.js 16 + React 19 + Tailwind CSS v4。
- **Content 后端**：`apps/api/content/`，FastAPI + PostgreSQL，现有 legacy 实现完整复用。
- **DAM 后端**：`apps/api/dam/`，当前仍是骨架，本阶段不实装。
- **API 路径**：本阶段按已生成 OpenAPI 和现有代码使用 `/api/v1/*`；`/api/v1/content/*` 是后续网关/路径收敛目标，不在本阶段迁移。
- **包管理**：统一使用 pnpm，禁止 npm/yarn/bun。

## 快速开始

前端本地开发：

```bash
cd frontend
pnpm install --ignore-workspace
pnpm dev
```

Content 后端本地开发：

```bash
cd apps/api/content
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8001
```

Content 容器环境：

```bash
cd docker/content
docker compose up --build
```

## 项目结构

```text
apps/
  api/
    content/     # Content 域 FastAPI 后端，当前完整复用
    dam/         # DAM 域 FastAPI 骨架，本阶段不实装
frontend/        # 真实 Next.js 前端
docs/
  Content/       # Content 域 source of truth 与 OpenAPI
  DAM/           # DAM 域蓝图
  common/        # 跨域协作、权限、迁移指南
  playbook/      # 验收与操作手册
legacy/          # 旧项目代码参考，只读
docker/          # 双域容器配置
```

## 当前阶段原则

- Content 后端完全复用，不重写、不迁表、不改 ORM。
- 前端逐页接 `contentApi`，接线页必须同步删除内联 mock/fallback。
- 设置页是第一探针：验证 LLM、媒体供应商、Oransim、飞书发布、日志与版本等现有后端契约。
- 平台名、Logo、镜像、OSS 配置等当前后端未提供的能力记录为后续契约，不在本阶段新增接口。
