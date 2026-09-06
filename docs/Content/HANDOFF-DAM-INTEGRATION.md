# DAM 域集成交接文档

> 交接日期：2026-09-05
> 交接人：前期开发人员
> 接收人：后续实施团队
> 状态：P0 任务待实施

## 一、背景与目标

**目标**：实现 Content 域与 DAM 域的完整集成，包括：
- 审批流程（Content 送审 → DAM 审核 → 回调结果）
- 素材引用（Content 选择 DAM 素材）
- 成片引用（Content 选择 DAM 已审核成片）

**当前状态**：
- ✅ 文档口径已统一（22 号契约 + 24 号架构）
- ✅ Content 侧基础设施已就绪（DamContractClient、HMAC 签名）
- ✅ DAM 侧基础路由存在，但需要补全 HMAC 鉴权和合同字段
- ⚠️ **浏览器仍直连 DAM**（错误架构，需要移除）
- ⚠️ DAM 缺少 `GET /actors/{id}` 接口（前端无法显示审批人信息）

## 二、核心决策（必读）

### 决策 1：浏览器不直连 DAM

**原因**：统一入口、完整审计、简化前端

**实施要求**：
- Content 创建 `/api/v1/dam-proxy/*` 代理端点
- DAM API 移除 JWT 鉴权，只接受 HMAC 签名
- 前端删除 `damApi`，统一使用 `contentApi`

### 决策 2：支持三类 Actor

**类型**：user（自然人）、ai_assistant（MCP Token）、service（系统任务）

**理由**：合规审计、责任归属

**实施优先级**：P1（后续任务，不阻塞 P0）

### 决策 3：DAM 提供 IAM 查询接口

**接口**：`GET /api/v1/iam/actors/{actor_id}`

**用途**：Content 查询审批人姓名、邮箱，用于前端展示

## 三、必读文档（按顺序）

1. **22 号契约**（`docs/Content/22-DAM域对接契约清单.md`）
   - D-01～D-08：Content → DAM 接口（送审、查询素材/成片）
   - C-01～C-04：DAM → Content 接口（审批回调、生命周期事件）
   - I-01～I-03：IAM 管理合同（**I-02 需要新增**）
   - 第 4 节：HMAC 签名规则（含固定测试向量）

2. **24 号架构**（`docs/Content/24-多域鉴权与代理架构.md`）
   - 第 3 节：鉴权链路（浏览器 → Content → DAM）
   - 第 4 节：P0 任务清单
   - ADR-001～ADR-003：架构决策记录

3. **23 号验收矩阵**（`docs/Content/23-DAM-CONTENT双域并行执行与统一验收矩阵.md`）
   - Gate 条件：`[B-DAM]`、`[B-ID-DATA]` 等

## 四、P0 任务清单

### P0-1：移除浏览器直连 DAM（Content 侧）

**优先级**：高
**预计工时**：2 天
**负责人**：Content 后端 + 前端

**后端任务**：

1. 删除错误端点
   ```bash
   # 文件：apps/api/content/app/api/dam_proxy.py
   # 删除：GET /api/v1/dam/user-profile
   ```

2. 创建代理端点（6 个）
   ```python
   # 新增路由：
   # GET /api/v1/dam-proxy/media
   # GET /api/v1/dam-proxy/media/{media_id}
   # GET /api/v1/dam-proxy/media/{media_id}/download
   # GET /api/v1/dam-proxy/videos
   # GET /api/v1/dam-proxy/videos/{video_id}
   # GET /api/v1/dam-proxy/videos/{video_id}/download

   # 每个端点：
   # 1. 解析用户 JWT（复用现有 get_current_user_id）
   # 2. 校验 DAM binding（user.dam_actor_id、workspace.dam_workspace_id）
   # 3. 调用 DamContractClient（已实现）
   # 4. 返回 DAM 响应
   ```

3. 测试
   ```bash
   # 单元测试：
   pytest apps/api/content/tests/test_dam_proxy.py

   # 集成测试：
   # 1. 用户登录 → 获取 JWT
   # 2. 调用 /dam-proxy/media → 验证 HMAC 签名
   # 3. DAM API 返回素材列表 → Content 转发给浏览器
   ```

**前端任务**：

1. 删除 `damApi` 客户端
   ```bash
   # 文件：frontend/src/lib/request/dam.ts
   # 动作：完全删除此文件
   ```

2. 修改素材选择器
   ```typescript
   // 文件：frontend/src/components/MediaSelector.tsx（示例）
   // 修改前：
   const response = await damApi.get(`/api/v1/dam/${workspaceId}/media`);

   // 修改后：
   const response = await contentApi.get(`/api/v1/dam-proxy/media`);
   ```

3. 修改成片选择器
   ```typescript
   // 类似素材选择器，改为 /dam-proxy/videos
   ```

**验收标准**：

- [ ] 浏览器 DevTools 中无直连 DAM 的请求
- [ ] `/dam-proxy/media` 返回素材列表（与原 DAM API 响应相同）
- [ ] 前端可正常选择素材和成片
- [ ] HMAC 签名验证通过

---

### P0-2：补全 DAM IAM GET 端点（DAM 侧）

**优先级**：高
**预计工时**：1 天
**负责人**：DAM 后端

**任务**：

1. 添加路由
   ```python
   # 文件：apps/api-dam/routers/iam.py

   @router.get("/actors/{actor_id}", response_model=ActorResponse)
   async def get_actor(
       actor_id: UUID,
       service_identity: ServiceIdentity = Depends(verify_service_hmac),
       db: Session = Depends(get_db)
   ):
       """
       查询 Actor 信息（HMAC 鉴权）
       用途：Content 查询审批人姓名、邮箱
       """
       actor = db.query(User).filter(
           User.id == actor_id,
           User.workspace_id == service_identity.workspace_id  # 租户隔离
       ).first()

       if not actor:
           raise HTTPException(status_code=404, detail="ACTOR_NOT_FOUND")

       return {
           "data": {
               "actor_id": str(actor.id),
               "workspace_id": str(actor.workspace_id),
               "display_name": actor.display_name,
               "email": actor.email,
               "dam_role": actor.dam_role,
               "enabled": actor.enabled,
               "created_at": actor.created_at.isoformat(),
               "updated_at": actor.updated_at.isoformat()
           },
           "meta": {
               "request_id": str(uuid.uuid4()),
               "correlation_id": service_identity.correlation_id,
               "contract_version": "dam-content.v1"
           }
       }
   ```

2. 测试
   ```bash
   # 单元测试：
   pytest apps/api-dam/tests/test_iam.py::test_get_actor

   # HMAC 签名测试：
   # 1. Content 调用 /iam/actors/{id}（正确 HMAC）
   # 2. 验证返回 display_name、email
   # 3. 跨租户隔离测试（Workspace A 查询 Workspace B 的 Actor → 404）
   ```

**验收标准**：

- [ ] Content 可通过 HMAC 签名查询 Actor 信息
- [ ] 返回字段包含 `display_name`、`email`、`dam_role`
- [ ] 跨租户隔离生效（404 不泄露信息）
- [ ] 前端可显示审批人姓名

---

### P0-3：DAM API 移除 JWT 鉴权（DAM 侧）

**优先级**：中（可与 P0-1/P0-2 并行）
**预计工时**：1 天
**负责人**：DAM 后端

**任务**：

1. 移除 D-01～D-08 的 `get_current_user` 依赖
   ```python
   # 修改前：
   @router.post("/review-tasks")
   async def create_review_task(
       current_user: User = Depends(get_current_user),  # ❌ 删除
       ...
   ):

   # 修改后：
   @router.post("/review-tasks")
   async def create_review_task(
       service_identity: ServiceIdentity = Depends(verify_service_hmac),  # ✅ 只保留 HMAC
       ...
   ):
   ```

2. 影响的路由
   ```
   POST   /api/v1/dam/{workspace_id}/review-tasks     (D-01)
   GET    /api/v1/dam/{workspace_id}/review-tasks/{id} (D-02)
   GET    /api/v1/dam/{workspace_id}/media            (D-03)
   GET    /api/v1/dam/{workspace_id}/media/{id}       (D-04)
   GET    /api/v1/dam/{workspace_id}/media/{id}/download (D-05)
   GET    /api/v1/dam/{workspace_id}/videos           (D-06)
   GET    /api/v1/dam/{workspace_id}/videos/{id}      (D-07)
   GET    /api/v1/dam/{workspace_id}/videos/{id}/download (D-08)
   ```

3. 测试
   ```bash
   # 验证 JWT 无法访问：
   curl -H "Authorization: Bearer <user_jwt>" \
        http://localhost:8001/api/v1/dam/<workspace_id>/media
   # 预期：401 INVALID_SERVICE_SIGNATURE

   # 验证 HMAC 可以访问：
   # 使用 DamContractClient 调用 → 200 OK
   ```

**验收标准**：

- [ ] D-01～D-08 只接受 HMAC 签名
- [ ] 用户 JWT 无法直接访问 DAM API
- [ ] Content 代理层可正常调用

## 五、代码位置速查

### Content 域（`apps/api/content/`）

```
app/
├── adapters/
│   ├── dam_contract.py          # DamContractClient（已实现）
│   └── dam_hmac_signer.py       # HMAC 签名工具（已实现）
├── api/
│   ├── dam_proxy.py             # ❌ 需要重写（删除 /user-profile，新增 /dam-proxy/*）
│   └── auth.py                  # JWT 认证（已实现）
├── application/
│   └── auth_service.py          # 用户登录服务（已实现）
├── schemas/
│   └── auth.py                  # SignInResponse（已包含 dam_actor_id）
└── dependencies/
    └── auth.py                  # get_current_user_id（已实现）

tests/
└── test_dam_proxy.py            # 需要新增
```

### DAM 域（`apps/api-dam/`）

```
routers/
├── iam.py                       # ⚠️ 需要添加 GET /actors/{id}
├── review_tasks.py              # ⚠️ 需要移除 JWT 依赖
├── media.py                     # ⚠️ 需要移除 JWT 依赖
└── videos.py                    # ⚠️ 需要移除 JWT 依赖

dependencies/
└── auth.py                      # verify_service_hmac（已实现）

tests/
└── test_iam.py                  # 需要补全
```

### 前端（`frontend/src/`）

```
lib/request/
├── content.ts                   # contentApi（已实现）
└── dam.ts                       # ❌ 需要删除

components/（示例，实际路径可能不同）
├── MediaSelector.tsx            # 需要修改（damApi → contentApi）
└── VideoSelector.tsx            # 需要修改（damApi → contentApi）
```

## 六、环境变量检查

**Content API（`.env`）**：

```bash
# DAM HMAC 密钥（Content → DAM）
DAM_HMAC_CURRENT_KEY_ID=content-dam-current
DAM_HMAC_CURRENT_SECRET=<your-secret>
DAM_HMAC_PREVIOUS_KEY_ID=content-dam-previous
DAM_HMAC_PREVIOUS_SECRET=<your-secret>

# DAM API 地址
DAM_API_BASE_URL=http://dam-api:8001
```

**DAM API（`.env`）**：

```bash
# Content HMAC 密钥（DAM 验证 Content 签名）
CONTENT_SERVICE_HMAC_CURRENT_KEY_ID=content-dam-current
CONTENT_SERVICE_HMAC_CURRENT_SECRET=<same-as-content>
CONTENT_SERVICE_HMAC_PREVIOUS_KEY_ID=content-dam-previous
CONTENT_SERVICE_HMAC_PREVIOUS_SECRET=<same-as-content>
```

**密钥必须匹配**，否则签名验证失败！

## 七、快速启动命令

```bash
# 启动 Content API
cd apps/api/content
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 启动 DAM API
cd apps/api-dam
uvicorn main:app --host 0.0.0.0 --port 8001 --reload

# 启动前端
cd frontend
pnpm dev

# 运行测试
pytest apps/api/content/tests/test_dam_proxy.py -v
pytest apps/api-dam/tests/test_iam.py -v
```

## 八、验收标准（完整）

### 功能验收

- [ ] 用户登录后，浏览器 Cookie 包含 JWT
- [ ] 调用 `/dam-proxy/media` 返回素材列表
- [ ] 前端素材选择器可正常显示素材
- [ ] 选择素材后，Content 可创建 Asset 引用
- [ ] 送审功能正常（Content → DAM 创建 ReviewTask）
- [ ] 审批回调正常（DAM → Content 回传结果）
- [ ] 审批任务详情显示审批人姓名（调用 I-02）

### 技术验收

- [ ] 浏览器 DevTools 无直连 DAM 的请求
- [ ] DAM API 拒绝 JWT 认证（401）
- [ ] HMAC 签名验证通过（使用固定测试向量）
- [ ] 跨租户隔离生效（404 不泄露信息）
- [ ] `pnpm -C frontend typecheck` 通过
- [ ] `pnpm -C frontend build` 通过
- [ ] 所有单元测试通过

## 九、注意事项

### 1. DAM 旧代码的"JWT 共用"需要移除

**问题**：DAM 代码中存在 `JWT_SECRET` 与 Content 共用的旧设计，这是错误的。

**修复**：
- DAM 的 D-01～D-08 只接受 HMAC 签名，不接受 JWT
- DAM 的浏览器端点（如果存在）使用 DAM 自己的 JWT，不与 Content 共用

### 2. 前端不要缓存 DAM 响应

**原因**：素材/成片的 `availability` 可能随时变化（删除、失效）

**建议**：
- 每次打开选择器都重新调用 `/dam-proxy/media`
- 如需缓存，TTL 不超过 1 分钟

### 3. HMAC 密钥轮换

**频率**：建议每 90 天轮换一次

**步骤**：
1. 生成新的 `current` 密钥
2. 旧的 `current` 变成 `previous`
3. 两边同步更新环境变量
4. 重启服务

## 十、交接问题答疑

**Q1：为什么不让浏览器直连 DAM？**

A：统一入口、完整审计、简化前端。详见 24 号架构 ADR-001。

**Q2：P1 任务（ActorContext）是否阻塞 P0？**

A：不阻塞。P1 是内部重构，不影响跨域契约。可以先完成 P0，后续再做 P1。

**Q3：如何测试 HMAC 签名？**

A：使用 22 号契约第 4.4 节的固定测试向量，确保双方得到相同的签名。

**Q4：DAM 前端是否需要修改？**

A：如果 DAM 有独立的前端管理界面，保持不变。本次修改只影响 Content 前端。

## 十一、后续任务（P1，非紧急）

- 重构 `auth_middleware.py` 支持三类 Actor
- 扩展审计日志格式（actor_type、on_behalf_of_user_id）
- 实现 DAM Actor 信息缓存（可选优化）
- 补全 AI 助手流程的验收测试

---

**交接完成，祝顺利！**

如有问题，请参考 22 号契约和 24 号架构文档。
