# 统一内容中台 Agent 协作指南

本文件是仓库级协作入口。进入代码前先读本文，再读 `docs/Content/00-AGENT-HANDOVER.md` 和对应域文档。

## 1. Source of Truth

- Content 域当前 source of truth：`docs/Content/00-AGENT-HANDOVER.md`、`docs/Content/api-contracts/openapi-schema.json`、`apps/api/content/app/`。
- 前端纪律：`frontend/AGENTS.md`。
- 当前运行 API 路径以现有 OpenAPI 为准：`/api/v1/*`。
- `/api/v1/content/*` 是后续路径收敛目标，本阶段不迁移 152 个端点。

## 2. 域边界

- Content 后端完全复用：不重写、不迁表、不改 ORM。
- DAM 后端本阶段不实装；只允许阅读 DAM 文档与骨架代码。
- 跨域 mock 仅允许用于 DAM 耦合联调，文件名或数据必须带 `mock` 标识。

## 3. 前端接线纪律

- 真实前端在 `frontend/`，不是 `apps/web`。
- 所有 Content 请求通过 `contentApi` 或基于它封装的 `frontend/src/lib/api/*` 模块。
- 接线页面必须删除内联 mock 和失败后“模拟成功”的 fallback。
- 本阶段设置页引入 SWR 统一读取状态；批量 Content 页面后续按同模式拆分。

## 4. 验收纪律

- 文档先行，然后代码，然后测试，最后真实容器和浏览器点击验收。
- 设置页验收以真实 cookie 登录为准，不以 localStorage mock token 作为成功依据。
- 浏览器点击验收手册维护在 `docs/playbook/browser-click-acceptance.md`，表头固定为“检查项 / 角色 / 结果 / 备注”。
