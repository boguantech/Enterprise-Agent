## Why

真实回放证明设置页和系统管理页存在私密字段投影、移动端布局、失败状态错写、技术错误直出和已退场动作仍可见等真实缺口（`ISSUE-01/02/05/06/07/08/28`，矩阵 `SET-01~10`、`SHELL-01`）。这些问题已经超出全量验收 change 的“记录证据”职责，需要在不新增请求层、不改变 Content 后端边界的前提下由独立实现 change 收口。

## What Changes

- 修正设置页普通用户 DTO/DOM 的私密字段投影，移除 token-like 分享 URL、复制动作、宿主升级命令和旧 executor 调试路径。
- 统一空配置、探针失败、空凭证、上游 4xx、网络失败和未接入能力的业务化错误/空态，不再把 `ok:false` 或 404/400 显示为“正常启用”。
- 修复移动端 Settings Tab 的换行/滚动布局，不改变设置页只能从头像菜单进入的导航约束。
- 以服务端业务结果驱动发布渠道 readiness；失败不得改变 ready 状态，也不得保留可误提交的表单。
- 为配置编辑/激活/删除和清理路径建立 `acceptance-` disposable fixture 规则与证据模板，不记录密钥。
- 只重跑绑定矩阵 ID，最后再做设置/外壳相关全量回归。

## Capabilities

### New Capabilities

- `content-settings-security-replay`: 设置页私密投影、业务化失败语义、退场动作和可清理验收写入的统一契约。

### Modified Capabilities

None. 本 change 不迁移设置模型，不新增认证方式，不改变 `/api/v1/*` 前缀。

## Impact

- Backend：settings/publish/capabilities DTO 投影、错误映射和必要的只读/清理接口行为。
- Frontend：`frontend/src/app/(dashboard)/settings/page.tsx`、现有 `settingsApi`/`publishApi`/`capabilitiesApi`、布局样式和状态组件。
- Tests：Content 后端定向测试、OpenAPI 对照、前端静态/type 测试和浏览器 `SET-*`/`SHELL-01` 证据。
- Boundary：复用 `contentApi`、SWR、现有设置组件和真实 cookie；不使用 localStorage mock token 判定成功。
