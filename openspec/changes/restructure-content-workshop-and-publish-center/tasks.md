# Tasks

## OpenSpec

- [x] 新建 `restructure-content-workshop-and-publish-center` 文档变更。
- [x] 补齐 proposal / design / tasks / frontend-spec / delta specs。

## 文档收口

- [x] 新增 ADR，固定“内容工坊与发布中心强分层、技术态下沉、发布入口后置”的产品与架构决策。
- [x] 回刷 Content handover、API 契约、功能盘点、平台矩阵、审计文档、自动发布总决策、浏览器点击验收手册和产品能力手册。
- [x] 为既有执行层 OpenSpec 文档补交叉引用，明确页面 IA 以本变更为准。

## 审计与校验

- [x] 用当前 React 与历史 legacy 流程对比，明确对象语义、页面职责、状态机和交互顺序。
- [x] 明确前端只复用现有 `/api/v1/*`、`creation`、`publishing_job`、`platform_account`、`publishing-executors`，不发明私有模型。
- [x] 运行 `openspec validate restructure-content-workshop-and-publish-center --strict`。
- [x] 进行文档静态审计，确保除历史记录/映射说明外，不再把当前页面口径写成 `发布编排`、`发布管理` 或 `发送队列`。

## 非目标

- [x] 本轮不修改前端代码。
- [x] 本轮不修改后端代码。
- [x] 本轮不实现 DAM 后端。

## 2026-08-28 审计问题 2 分摊收口

- [ ] [问题2][FE-CONTRACT-02] 对工坊/发布中心受影响静态合同执行最小修复，复用既有 API、组件和状态机；独立验收：`node --test frontend/tests/*.test.mjs`（受影响合同）、`pnpm --dir frontend typecheck`、`pnpm --dir frontend build`、桌面/窄屏浏览器回放。四态：implemented partial / tested blocked / verified blocked。
