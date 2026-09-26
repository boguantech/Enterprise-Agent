## ADDED Requirements

### Requirement: Global governance surfaces are reachable from the product

Provider 授权、Provider 配置、能力预设、配额、用量、内容审计六个全局治理面 SHALL 在管理入口有可达的产品路径，并 SHALL 对已实现的后端端点完成真实读写。后端端点存在 SHALL NOT 构成能力完成。

全部六个治理端点 SHALL 保持 global-admin-only：非全局管理员的身份（含 workspace 管理员）访问时 SHALL 一律被拒绝，SHALL NOT 因本 change 的 UI 接线而放宽。

#### Scenario: 全局管理员逐条可达

- **WHEN** 全局管理员打开治理面
- **THEN** Provider 授权、Provider 配置、能力预设、配额、用量、内容审计六项 SHALL 各自可用，且读取与写入 SHALL 命中对应的真实端点并持久化

#### Scenario: Workspace 管理员不得触及治理面

- **WHEN** 一个 workspace 管理员身份请求任一治理端点
- **THEN** 请求 SHALL 被拒绝（403），且 SHALL NOT 因前端接线而在 UI 上暴露或回退为可用

#### Scenario: 写操作有明确后果提示

- **WHEN** 全局管理员在治理面执行任一写入（新建或修改 Provider 配置、能力预设、配额、Provider 授权）
- **THEN** 该写入 SHALL 命中真实端点并持久化，且 SHALL 在提交前给出该操作的后果提示

### Requirement: Governance responses are redacted for non-technical operators

治理面的响应 SHALL 在服务端按投影脱敏后下发，SHALL NOT 直接透传内部实现细节。具体：

- 内容审计的 `output_summary` / `request_summary` SHALL NOT 包含内部文件系统路径（形如 `/uploads/...` 的存储路径）；
- Provider 配置响应 SHALL NOT 下发凭据键名清单或凭据值；
- 治理面 SHALL NOT 出现面向开发者的英文大段字段。

治理面面向非技术运维人员，其展示项 SHALL 是配置与选项，SHALL NOT 是路径、业务原文或技术标识符。

#### Scenario: 审计不泄漏内部存储路径

- **WHEN** 一条内容审计记录被读取
- **THEN** 响应中 SHALL NOT 出现 `/uploads/...` 形式的内部路径或对象存储键

#### Scenario: Provider 配置不泄漏凭据结构

- **WHEN** Provider 配置列表被读取
- **THEN** 响应 SHALL NOT 包含凭据值，也 SHALL NOT 下发给前端凭据键名清单

#### Scenario: 枚举以中文标签呈现

- **WHEN** 治理面展示 capability、provider_kind、object_type、status 等枚举值
- **THEN** UI SHALL 以中文标签呈现，SHALL NOT 直接显示 `text_llm`、`dam_downloader` 一类技术枚举

### Requirement: Usage and content-audit support Workspace scoping

用量与内容审计 SHALL 支持按 Workspace 过滤，使多 Workspace 部署可按租户查看。缺少该过滤会使多租户数据只能全量裸列，无法回答"某租户用了多少"。

#### Scenario: 按 Workspace 过滤用量

- **WHEN** 全局管理员以某个 `workspace_id` 查询用量或内容审计
- **THEN** 返回结果 SHALL 仅包含该 Workspace 的记录，且总数 SHALL 与过滤后的结果集一致

#### Scenario: 未提供过滤时行为不变

- **WHEN** 未提供 `workspace_id` 查询用量或内容审计
- **THEN** 行为 SHALL 与既有实现保持一致，返回全部记录的分页结果
