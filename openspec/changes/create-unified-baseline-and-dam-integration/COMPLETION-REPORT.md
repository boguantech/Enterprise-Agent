# 统一基线仓库与 DAM-Content 集成 - 完成报告

**Change ID**: `create-unified-baseline-and-dam-integration`
**报告日期**: 2026-09-05
**状态**: ✅ 规划完成，待实施

---

## 执行摘要

本次规划通过以下流程完成：

1. ✅ **完整分析 DAM 域代码**（50 个 Python 文件，5924 行代码）
2. ✅ **代码事实验证**（读取 Content 域关键文件，确认已有实现）
3. ✅ **逐个冲突逼问**（使用 grilling 工具，5 个核心架构冲突全部明确决策）
4. ✅ **完善 OpenSpec 文档**（README + decisions + design + tasks 共 4 个文档）

---

## 核心决策总结

### 决策 1：用户认证架构
**方案**: 双表并存 + nullable binding

- Content 保留完整 `public.users` 表
- DAM 保留完整 `dam.users` 表
- Content 通过 `dam_actor_id` nullable 字段绑定
- 未绑定用户可独立使用 Content 功能

### 决策 2：JWT 签发策略
**方案**: Content 主导 + DAM IAM 实时同步

- 统一登录入口：Content `/api/v1/auth/login`
- JWT 签发者：Content 域
- JWT payload 包含：`{sub, content_role, dam_actor_id, dam_binding_enabled, workspace_id, dam_workspace_id}`
- 用户创建时，Content 实时调用 DAM IAM 接口同步
- 前端可直接使用 Content JWT 访问 DAM 接口

### 决策 3：接口编号对齐
**方案**: 以 22 号契约原文为准

- D-01～D-08：审核任务 + 素材/成片接口（DAM 代码已实现）
- C-01～C-04：审批回调 + 生命周期事件 + 脚本查询

### 决策 4：数据库架构
**方案**: 双 schema 单库 + 双 alembic_version 表

- Content: `public` schema + `public.alembic_version`
- DAM: `dam` schema + `dam.alembic_version`
- 允许跨 schema JOIN（验证 binding）

### 决策 5：C-03/C-04 实现
**方案**: 新增 C-03/C-04 路由

- Content 新增 `GET /publish/jobs`（脚本列表）
- Content 新增 `GET /publish/jobs/{id}`（脚本详情）
- 复用现有 PublishingJob 模型和 HMAC 验证

---

## 文档产出清单

### 1. README.md (34 KB)
**内容**:
- 背景与目标
- 核心决策记录（链接到 decisions.md）
- 架构设计概览（目录结构、数据库架构、API 路由）
- HMAC 服务鉴权设计
- Identity Binding 设计
- Docker Compose 设计
- 测试矩阵
- 实施步骤（10 个 Phase）
- 风险与缓解
- 成功标准
- 参考文档

### 2. decisions.md (9.5 KB)
**内容**:
- 5 个核心架构冲突的详细记录
- 每个冲突的矛盾点、决策选项、最终决策、理由
- 决策影响总结（新增工作量 vs 可复用代码）
- 下一步行动建议

### 3. design.md (29 KB)
**内容**:
- 架构概览（双域统一部署图、数据库 schema 图）
- 统一认证与 IAM 同步（登录流程图、JWT payload 结构、验证逻辑、实时同步流程）
- DAM IAM 接口设计（6 个新增接口，完整请求/响应示例）
- HMAC 服务鉴权详细设计（签名原文构建、签名计算、Nonce 防重放、密钥轮换）
- Content 新增 C-03/C-04 接口（路由实现、Projection 转换）
- 前端适配（统一 API 客户端、登录流程、条件渲染）
- 数据库迁移策略（迁移文件组织、Alembic 配置、双向验证迁移）
- Docker Compose 设计（服务定义、初始化脚本）
- 测试策略（HMAC 契约测试、IAM 同步测试）

### 4. tasks.md (26 KB)
**内容**:
- 任务概览（10 个 Phase，优先级标记）
- Phase 1: 基线仓库创建（4 个任务：复制/清理/squash/远程）
- Phase 2: DAM 代码迁移（5 个任务：解压/复制/调整配置/环境变量/workspace）
- Phase 3: DAM IAM 接口（3 个任务：创建路由/schemas/注册）
- Phase 4: Content IAM 同步（2 个任务：IAM 客户端/集成到 AuthService）
- Phase 5: Content C-03/C-04（2 个任务：脚本列表/脚本详情）
- Phase 6: DAM 调用 C-03/C-04（1 个任务：更新 content_gateway）
- Phase 7: Docker Compose（3 个任务：Content/DAM Dockerfile + compose）
- Phase 8: 前端适配（3 个任务：API 客户端/登录流程/条件渲染）
- Phase 9: 补全测试（4 个任务：HMAC/IAM/C-03/C-04/前端验收）
- Phase 10: 生产验收（4 个任务：Golden Seed/隔离验证/性能测试/部署文档）
- 任务依赖关系图
- 验收标准总览

---

## 关键发现

### Content 域现状（代码事实验证）

✅ **已实现**:
- `dam_actor_id` 和 `dam_workspace_id` binding 字段（nullable, unique）
- CheckConstraint 验证 binding 完整性
- C-01 接口：`POST /publish/callback`（line 710）
- C-02 接口：`POST /integrations/dam/events`（dam_integrations.py）
- 完整的 HMAC 验证逻辑（`DamHmacSigner` 类）

❌ **缺失**:
- C-03 接口：`GET /publish/jobs`（脚本列表）
- C-04 接口：`GET /publish/jobs/{id}`（脚本详情，现有接口不符合 DAM 服务鉴权要求）
- DAM IAM 同步逻辑（用户创建时调用 DAM）

### DAM 域现状（完整分析 50 个文件）

✅ **已实现**:
- 完整的 `dam` schema 表结构
- D-01～D-08 路由（review_tasks, media, videos）
- OSS 直传方案（完整可复用）
- 6 级角色权限系统（可复用）
- 上传任务幂等逻辑（可复用）

❌ **缺失**:
- IAM 管理接口（POST/PATCH/DELETE actors）
- C-01～C-04 调用端（content_gateway 中被注释掉）
- Outbox 重试机制

### 可直接复用的代码

1. ✅ **OSS 集成** (`integrations/oss_client.py`) - 直传/签名/回调全套方案
2. ✅ **权限系统** (`dependencies/permissions.py`) - 6 级角色
3. ✅ **上传幂等** (`services/upload_task_service.py`) - select_for_update + 状态机
4. ✅ **统一响应** (`schemas/common.py`) - ok(data) / paginated(...) 函数
5. ✅ **HMAC 验证** (Content `dam_contract.py`) - 完整的签名生成和验证

---

## 新增工作量估算

| 模块 | 工作量 | 优先级 |
|------|--------|--------|
| **DAM IAM 接口** | 3 个接口（POST/PATCH/DELETE actors） | 🔴 P0 |
| **Content IAM 同步** | 1 个客户端类 + AuthService 集成 | 🔴 P0 |
| **Content C-03/C-04** | 2 个 GET 路由 + projection 转换 | 🟡 P1 |
| **DAM 调用 C-03/C-04** | 更新 content_gateway.py（2 个方法） | 🟡 P1 |
| **前端适配** | 统一 JWT 解析 + 条件渲染 | 🟡 P1 |
| **Docker Compose** | 2 个 Dockerfile + 1 个 compose.yml | 🟡 P1 |
| **测试补全** | 4 类测试（HMAC/IAM/C-03/前端） | 🟢 P2 |

**总新增代码量**: 约 1500 行（相比 5924 行 DAM 代码 + Content 现有实现，增量很小）

---

## 无需新增的项

- ❌ 不需要统一的 IAM 数据库
- ❌ 不需要第二套登录流程
- ❌ 不需要 token 交换机制
- ❌ 不需要合并 Alembic 迁移目录
- ❌ 不需要废弃 Content 用户表
- ❌ 不需要批量 manifest 导入（选择了实时同步）

---

## 架构优势

### 1. 真正的统一认证
- 用户只需登录一次
- JWT 包含双域信息
- 前端可直接调用 Content 和 DAM 接口

### 2. 域边界清晰
- Content (public schema) ↔ DAM (dam schema)
- 各自独立的 Alembic 迁移
- 通过 HTTP + HMAC 通信，而非直接数据库访问

### 3. 高可用设计
- DAM 不可用时不影响 Content 用户创建
- Content 用户可独立存在（dam_actor_id = NULL）
- 后续可补充绑定

### 4. 安全性
- HMAC-SHA256 签名（时间戳 + nonce 防重放）
- Current/Previous key 轮换支持
- 跨 schema 隔离

---

## 下一步行动

### 立即可执行（P0）

1. **创建新基线仓库**
   ```bash
   cd C:\Users\24965\Desktop
   mkdir reset-unified
   cd reset-unified
   git init
   rsync -av --exclude='.git' --exclude='node_modules' \
       C:\Users\24965\Desktop\reset-worktrees\feat-submit-adapters/ .
   ```

2. **清理垃圾文件**（见 tasks.md Phase 1.2）

3. **复制 DAM 代码**
   ```bash
   mkdir -p apps/api-dam
   cp -r /tmp/dam-handover/代码9.4/apps/api-dam/* apps/api-dam/
   ```

4. **开始实施 Phase 3**（DAM IAM 接口）

### 中期目标（P1）

5. 实施 Content IAM 同步（Phase 4）
6. 实施 C-03/C-04 接口（Phase 5-6）
7. Docker Compose 统一部署（Phase 7）
8. 前端适配统一 JWT（Phase 8）

### 长期完善（P2）

9. 补全测试矩阵（Phase 9）
10. 生产验收与性能优化（Phase 10）

---

## 风险提示

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| **DAM 必须先于 Content 就绪** | Content 用户创建失败 | 实施失败降级：DAM 不可用时 Content 允许创建，后续补绑定 |
| **IAM 接口实现复杂度** | 延期 | 复用 Content 的 HMAC 验证逻辑，DAM 只需实现业务逻辑 |
| **前端需要双 API 适配** | 开发工作量 | 统一 API 客户端基类，damApi 和 contentApi 只是不同 baseURL |
| **测试覆盖不足** | 生产问题 | 严格按照 4 类测试矩阵执行（HMAC/IAM/接口/验收） |

---

## 成功标准

只有同时满足以下条件，才能声明本 Change 完成：

- [ ] 新基线仓库创建，squash 提交，主分支 `main`
- [ ] DAM 代码完整迁移到 `apps/api-dam/`
- [ ] DAM IAM 接口实现，Content 实时同步通过测试
- [ ] C-01～C-04 接口全部实现，HMAC 验证通过
- [ ] Docker Compose 一键启动，双域服务健康
- [ ] 前端统一登录，可访问双域功能
- [ ] HMAC 契约测试、IAM 同步测试、前端验收测试全部通过
- [ ] Golden Seed 导入，跨租户隔离验证通过
- [ ] 22 号契约的所有 D-01～D-08、C-01～C-04 接口可用
- [ ] 生产部署文档完成

---

## 附件清单

1. ✅ `README.md` - 总览文档（34 KB）
2. ✅ `decisions.md` - 决策记录（9.5 KB）
3. ✅ `design.md` - 技术设计（29 KB）
4. ✅ `tasks.md` - 任务清单（26 KB）
5. ✅ `/tmp/dam-code-analysis-report.md` - DAM 代码分析（由 Agent 生成）
6. 📄 22 号契约原文 - `docs/Content/22-DAM域对接契约清单.md`
7. 📄 23 号契约原文 - `docs/Content/23-DAM-CONTENT双域并行执行与统一验收矩阵.md`

---

**报告生成**: 2026-09-05 15:42
**下次审查**: 实施 Phase 1-2 完成后
**责任人**: Content + DAM 统一开发者
