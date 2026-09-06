# 数据模型与API契约 — 通用模板

> 本模板供DAM和Content两个域的开发者使用，按此模板产出各自域的数据模型和API契约文档。
> 两个域各自产出后，再碰头解决冲突与不一致。

---

## 第一部分：数据模型模板

### 1.1 实体定义模板

每个实体（表）使用以下格式定义：

```markdown
## 实体: [实体名称]

### 表名
`[schema].[table_name]`

### 业务描述
这个实体负责什么、在什么业务场景下使用、由哪个域维护。

### 字段清单

| 字段名 | 类型 | 约束 | 默认值 | 说明 |
|--------|------|------|--------|------|
| id | UUID | PK | uuid_generate_v4() | 主键 |
| workspace_id | UUID | FK→workspaces.id, NOT NULL | — | 所属Workspace |
| [field1] | [type] | [约束] | [默认值] | [中文说明] |
| ... | ... | ... | ... | ... |
| created_at | timestamptz | NOT NULL | now() | 创建时间 |
| updated_at | timestamptz | NOT NULL | now() | 更新时间 |

### 索引

| 索引名 | 字段 | 类型 | 说明 |
|--------|------|------|------|
| idx_[table]_[field] | [field] | btree | [查询场景说明] |
| idx_[table]_[复合] | [field1, field2] | btree | [查询场景说明] |

### 关联关系

| 关系 | 目标表 | 说明 |
|------|--------|------|
| 多对一 | [target_table] | 通过 [field] 关联 |
| 一对多 | [target_table] | 通过 [field] 关联 |

### 枚举值（如有）

| 字段 | 值 | 说明 |
|------|----|------|
| status | pending | 初始状态 |
| | active | 已激活 |
| | disabled | 已禁用 |

### 备注/注意事项
- 需要考虑的并发问题
- 历史数据迁移注意事项
- 特殊查询场景
```

### 1.2 使用示例

以Content域的 `proposals` 表为例：

```markdown
## 实体: 选题 (Proposal)

### 表名
`content.proposals`

### 业务描述
选题是内容创作的起点，由Content Admin在Content域创建。
创建后发布到DAM侧进入审核管线，由DAM Admin审核。
审核通过后可作为AI生成脚本的输入。

### 字段清单

| 字段名 | 类型 | 约束 | 默认值 | 说明 |
|--------|------|------|--------|------|
| id | UUID | PK | gen_random_uuid() | 主键 |
| workspace_id | UUID | FK→core.workspaces.id, NOT NULL | — | 所属Workspace |
| title | varchar(200) | NOT NULL | — | 选题标题 |
| description | text | — | — | 选题描述 |
| attachments | jsonb | — | '[]' | 附件列表（MediaFile ID数组） |
| status | varchar(30) | NOT NULL | 'draft' | 状态枚举 |
| review_task_id | UUID | FK→dam.review_tasks.id, nullable | — | 关联审核任务ID |
| created_by | UUID | FK→core.users.id, NOT NULL | — | 创建者 |
| published_at | timestamptz | nullable | — | 发布到DAM审核的时间 |
| created_at | timestamptz | NOT NULL | now() | 创建时间 |
| updated_at | timestamptz | NOT NULL | now() | 更新时间 |

### 索引

| 索引名 | 字段 | 类型 | 说明 |
|--------|------|------|------|
| idx_proposals_workspace | workspace_id | btree | 按Workspace查询 |
| idx_proposals_status | status | btree | 按状态过滤 |
| idx_proposals_ws_status | workspace_id, status | btree  | Workspace内按状态查询 |

### 关联关系

| 关系 | 目标表 | 说明 |
|------|--------|------|
| 多对一 | core.workspaces | 所属Workspace |
| 多对一 | core.users | 创建者 |
| 一对多 | content.shooting_scripts | 关联的拍摄脚本 |

### 枚举值

| 字段 | 值 | 说明 |
|------|----|------|
| status | draft | 草稿，Content Admin编辑中 |
| | published | 已发布到DAM，等待审核 |
| | dam_reviewing | DAM侧审核中 |
| | dam_approved | DAM审核通过 |
| | dam_rejected | DAM审核被驳回 |

### 备注
- 被驳回后Content Admin可修改重新发布，status回到published
- attachments字段存MediaFile ID数组，实际URL通过共享API层实时获取
```

---

## 第二部分：API契约模板

### 2.1 接口定义模板

每个API端点使用以下格式定义：

```yaml
# ============================================
# API: [接口名称]
# 域: [dam/content/core]
# 最后更新: [日期]
# 维护者: [开发者名称]
# ============================================

endpoint: [HTTP方法] [路径]
summary: [一句话描述]
description: [详细说明，包括业务场景]

# --- 请求参数 ---
parameters:
  - name: [path_param]
    in: path
    required: true
    schema:
      type: [string/integer/uuid]
    description: [说明]

  - name: [query_param]
    in: query
    required: false
    schema:
      type: [string/integer]
    description: [说明]

# --- 请求体（POST/PUT/PATCH） ---
request_body:
  required: true
  content:
    application/json:
      schema:
        type: object
        required:
          - [必填字段1]
        properties:
          [field1]:
            type: [string/integer/array/object]
            description: [说明]
            example: [示例值]
          [field2]:
            type: array
            items:
              type: [类型]
            description: [说明]

# --- 响应 ---
responses:
  200:
    description: 成功
    content:
      application/json:
        schema:
          type: object
          properties:
            data:
              type: object
              properties:
                [field1]:
                  type: [类型]
                  description: [说明]
            total:
              type: integer
              description: 总数（列表接口）

  400:
    description: 参数错误
    content:
      application/json:
        schema:
          type: object
          properties:
            detail:
              type: string
              description: 错误描述

  401:
    description: 未认证

  403:
    description: 无权限

  404:
    description: 资源不存在

# --- 权限要求 ---
permissions:
  - [权限代码1]  # 如 dam:media:view
  - [权限代码2]

# --- 备注 ---
notes: |
  - 特殊的业务规则
  - 与其它端的依赖关系
  - 限流/重试策略
```

### 2.2 通用响应格式

```json
{
  "data": { ... },           // 单个对象
  // 或
  "data": [ ... ],           // 数组
  // 或分页
  "data": [ ... ],
  "total": 100,
  "page": 1,
  "page_size": 20,
  // 错误时
  "detail": "错误描述",
  // 可选元数据
  "meta": {
    "request_id": "req_xxx"
  }
}
```

### 2.3 跨域接口清单模板

两个域之间需要约定的接口，填入下表：

```markdown
## 跨域接口清单

### DAM→Content 提供的接口
| # | 接口名 | 方法 | 路径 | 提供方 | 消费方 | 优先级 |
|---|--------|------|------|--------|--------|--------|
| 1 | 素材搜索 | GET | /api/v1/dam/media | DAM | Content | P0 |
| 2 | ... | ... | ... | DAM | Content | ... |

### Content→DAM 提供的接口
| # | 接口名 | 方法 | 路径 | 提供方 | 消费方 | 优先级 |
|---|--------|------|------|--------|--------|--------|
| 1 | 已发布脚本列表 | GET | /api/v1/content/scripts | Content | DAM | P0 |
| 2 | ... | ... | ... | Content | DAM | ... |
```

---

## 第三部分：冲突协调记录模板

两个域各自完成数据模型和API契约后，碰头检查冲突，记录如下：

```markdown
## 冲突协调: [冲突主题]

### 涉及方
- DAM侧定义: [描述DAM侧的字段/接口定义]
- Content侧定义: [描述Content侧的字段/接口定义]

### 冲突点
[具体描述两者的不一致之处]

### 解决方案
[协商后的一致结论]

### 影响范围
- 需要修改的文件:
- 需要通知的人员:
- 对进度的影响:

### 确认签名
- [ ] DAM开发者确认
- [ ] Content开发者确认
- [ ] 记录日期:
```

### 常见冲突类型

| 冲突类型 | 例子 | 解决方法 |
|---------|------|---------|
| 字段类型不一致 | DAM定义status为varchar(20)，Content预期需要varchar(30) | 取较大值 |
| 枚举值不同 | DAM的状态枚举缺一种Content需要的状态 | 补充枚举值 |
| 接口返回字段缺失 | Content需要的字段DAM接口没返回 | 扩展接口返回字段 |
| 分页格式不同 | DAM用page/page_size，Content用offset/limit | 统一格式 |
| 命名不一致 | DAM叫media_id，Content叫file_id | 统一命名规范 |
| 审核状态流转歧义 | Content发布后状态跳转路径有分歧 | 画状态机图达成一致 |
