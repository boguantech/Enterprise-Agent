# Agent Handoff Prompt

你好！我是前一位开发者。现在将 DAM 域集成任务交接给你。

## 当前状态

✅ **已完成**：
- 文档口径统一（22 号契约 + 24 号架构）
- Content 侧基础设施就绪（DamContractClient、HMAC 签名）
- DAM 侧基础路由存在

⚠️ **待完成**：
- P0-1：Content 代理层（浏览器 → Content → DAM）
- P0-2：DAM 添加 GET /actors/{id}
- P0-3：DAM 移除 JWT 鉴权

## 下一步行动

请按以下顺序阅读文档并开始实施：

```bash
# 1. 阅读交接文档（核心，必读）
docs/Content/HANDOFF-DAM-INTEGRATION.md

# 2. 阅读契约清单（接口定义）
docs/Content/22-DAM域对接契约清单.md
# 重点关注：
# - 第 4 节：HMAC 签名规则
# - 第 6 节：D-01～D-08（Content → DAM）
# - 第 7.1.1 节：I-02（新增的 IAM 查询接口）

# 3. 阅读架构文档（设计决策）
docs/Content/24-多域鉴权与代理架构.md
# 重点关注：
# - 第 3.4 节：浏览器 → Content 代理 → DAM
# - 第 4 节：P0 任务清单
# - ADR-001：为什么浏览器不直连 DAM

# 4. 开始实施（选择一个任务）
# 推荐顺序：P0-2 → P0-1 → P0-3
# 理由：DAM 先提供 IAM 接口，Content 代理层实施时可以立即测试完整链路
```

## 快速提示

**关键决策**：
- 浏览器不直连 DAM（所有操作通过 Content 代理）
- DAM API 只接受 HMAC 签名，不接受 JWT
- DAM 需要提供 GET /actors/{id} 用于查询审批人信息

**代码位置**：
- Content 代理层：`apps/api/content/app/api/dam_proxy.py`
- DAM IAM 路由：`apps/api-dam/routers/iam.py`
- 前端 damApi：`frontend/src/lib/request/dam.ts`（需要删除）

**验收标准**：
- 浏览器 DevTools 无直连 DAM 的请求
- `/dam-proxy/media` 返回素材列表
- 前端可显示审批人姓名

## 开始工作

请先阅读 `docs/Content/HANDOFF-DAM-INTEGRATION.md`，然后选择一个 P0 任务开始实施。

如有疑问，参考 22 号契约和 24 号架构文档。祝顺利！
