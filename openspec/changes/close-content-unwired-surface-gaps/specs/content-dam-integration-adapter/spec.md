## ADDED Requirements

### Requirement: DAM download exposes single-object, folder-archive and batch-selection modes

DAM 素材与成片的下载 SHALL 支持三种模式，且每种模式 SHALL 有明确的产品入口与真实端点：单对象下载（已交付，本 change 不改其合同）、文件夹归档下载、以及多选批量下载。文件夹归档 SHALL 复用既有的异步打包任务链路（`dam.folder_download_tasks` + `dam-folder-worker`），**不得**为任何尺寸的文件夹返回 `503 FOLDER_DOWNLOAD_PROVIDER_UNAVAILABLE`。批量下载 SHALL NOT 由后端新增打包能力，SHALL 由前端对所选对象逐个调用其单对象下载端点实现。

Content 侧的 `dam-proxy` SHALL 转发文件夹下载的创建与轮询两条链路，使浏览器可在同源入口完成整个流程。

#### Scenario: 任意尺寸的文件夹都可归档

- **WHEN** 一个已授权身份对某文件夹发起下载
- **THEN** 系统 SHALL 创建一条 `folder_download_tasks` 记录并返回 `task_id`，无论该文件夹总大小为何；SHALL NOT 因文件夹小于某个阈值而返回 provider 不可用

#### Scenario: 归档任务经轮询收敛到真实终态

- **WHEN** 前端用返回的 `task_id` 轮询下载任务
- **THEN** 任务 SHALL 由 `dam-folder-worker` 真实打包为 ZIP 并上传对象存储，终态 SHALL 为 `done` 且携带可下载的短期 URL；任务失败时 SHALL 为 `failed` 且带错误原因，SHALL NOT 停留 `pending` 或伪造成功

#### Scenario: 批量下载走前端串行单对象下载

- **WHEN** 用户在多选状态下发起批量下载
- **THEN** 前端 SHALL 对每个选中对象解析其资源类型并调用对应的单对象下载端点，SHALL NOT 调用后端的批量打包端点

#### Scenario: 判定资源类型的地方只有一处

- **WHEN** 同一业务对象在 `/dam`、`/dam/videos`、`/dam/audits` 任一处被下载
- **THEN** 三个页面 SHALL 通过同一个共享判定入口决定使用素材端点还是成片端点，使同一对象在三页得到同一端点与同一结果

### Requirement: 下载链路在跨域合同中登记为 D-05 子章节

文件夹下载的两条链路 SHALL 作为 **D-05（素材短期访问）的子章节**登记在 `DAM 侧实现使用说明.md` 中，包含路由、鉴权要求、响应字段与轮询语义。由于本项为纯新增端点且不修改任何既有 payload 形状，`contract_version` SHALL 保持 `dam-content.v1`；合同变更 SHALL 走"兼容字段扩展"路径。该文档的交付清单与联调清单中涉及 D-05 的条目 SHALL 同步更新。

#### Scenario: 合同文档与实现一致

- **WHEN** 实现完成文件夹下载
- **THEN** `DAM 侧实现使用说明.md` 的 D-05 章节 SHALL 已描述两条新路由及其响应字段，且 `contract_version` 仍为 `dam-content.v1`

#### Scenario: 两侧 OpenAPI 与合同测试同步

- **WHEN** 文件夹下载路由被加入 DAM
- **THEN** 双方 OpenAPI SHALL 反映该路由，且 DAM 的 OpenAPI 基线测试 SHALL 覆盖它

## REMOVED Requirements

### Requirement: DAM proposal module is exposed as a contract surface

**Reason**: DAM 侧 `proposals` 模块的 6 条路由（`GET/POST /proposals/local`、`GET/PATCH/DELETE /proposals/local/{id}`、`GET /proposals/local/{id}/download`）无任何调用方：Content 的 `dam_contract.py`、`dam_iam_client` 与 `dam-proxy` 均未引用，`dam.dam_proposals` 表记录数为 0。Content 侧同族能力 `/content/proposals` 已退场，两侧口径长期不一致。

**Migration**: 从 DAM 路由注册与 OpenAPI 基线中移除该模块。`dam_proposals` 表与其 Alembic 迁移历史 SHALL 保留（不回收历史迁移），仅停止路由暴露。

### Requirement: Finished-video review task is queryable per video

**Reason**: `GET /api/v1/dam/{workspace_id}/videos/{video_id}/review-task` 无任何调用方（含 `dam-proxy` 与 `dam_contract.py`）。审核能力已由审核中心 `/dam/audits`（读审核详情）与 `/dam/videos`（列表内联审核）承担，保留第二条未被使用的查询路径违反"同族能力只有一种实现"。

**Migration**: 移除该路由，成片审核查询统一收敛到审核中心。DAM 的 review-tasks 列表与审核提交路由保持不动。

### Requirement: 分页查询必须返回确定性的行集合

任何使用偏移与条数分页的列表查询 SHALL 使用全序排序键，使同一请求在数据未变化时返回同一结果集。仅按时间戳排序不构成全序 —— 同批写入的行时间戳并列，数据库可任意返回其物理顺序。

排序键 SHALL 追加一个唯一列作为并列时的次序依据。

#### Scenario: 同一请求重复执行返回同一行

- **WHEN** 对未变化的数据集重复执行同一个分页请求
- **THEN** 每次 SHALL 返回同一批行，SHALL NOT 因数据库返回并列行的顺序不同而改变结果

#### Scenario: 跨页不重不漏

- **WHEN** 按页遍历一个总数大于单页容量的列表
- **THEN** 各页行的并集 SHALL 恰好等于全部匹配行，SHALL NOT 出现同一行出现在两页或缺行
