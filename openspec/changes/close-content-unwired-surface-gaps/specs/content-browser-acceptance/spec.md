## ADDED Requirements

### Requirement: Unwired and dead surfaces are converged rather than left ambiguous

每一个"后端已实现但产品面无路径"或"产品面有承诺但后端无能力"的表面 SHALL 收敛为二选一：真实接线，或移除承诺。SHALL NOT 保留第三种含糊状态（控件可点击但行为不存在、路由存在但无调用方、文案承诺但实现不符）。

收敛结论 SHALL 逐条记录，包含判定依据（调用方扫描结果或真实探针状态）与责任 owner。

#### Scenario: 无调用方的同义路由被移除

- **WHEN** 一条路由经调用方扫描确认无任何引用（含前端、其他后端模块、MCP 与脚本）
- **THEN** 该路由 SHALL 被移除，且相关的 OpenAPI 基线、契约文档与静态测试 SHALL 同步更新

#### Scenario: 内部能力不因路由移除而丢失

- **WHEN** 一条 HTTP 路由被移除，但其底层应用层函数被其他模块直接引用
- **THEN** 应用层函数 SHALL 保留，仅移除 HTTP 暴露面

#### Scenario: 删除前必须确认无调用方

- **WHEN** 判定一条路由为死代码
- **THEN** 该判定 SHALL 基于可复现的调用方扫描，SHALL NOT 基于"看起来没人用"的推断

### Requirement: Every claim of completion carries reproducible browser evidence

本 change 的每一项 SHALL 以真实浏览器点击 + HTTP 状态 + 数据库复读 + 页面刷新 + 精确清理取证，并作为一行追加进机器证据文件。代码存在、静态测试通过、页面可达、历史截图均 SHALL NOT 构成通过。

未通过项 SHALL 收敛为失败或阻塞之一：断言明确失败记失败；外部前置缺失记阻塞并写明 owner 与解除条件，SHALL NOT 制造业务失败或成功。

#### Scenario: 接线项以完整链取证

- **WHEN** 一项产品接线被声明完成
- **THEN** 证据链 SHALL 包含真实点击、主请求状态、复读的持久事实、刷新后的一致性与清理结果

#### Scenario: 外部前置缺失记阻塞而非失败

- **WHEN** 一项因外部前置（Provider 未终态、平台账号未授权、延期项）不可执行
- **THEN** 该项 SHALL 记为阻塞并写明 owner 与解除条件，且 SHALL NOT 占用产品分母

#### Scenario: 修复者不自证通过

- **WHEN** 一项由某 Agent 修复完成
- **THEN** 该项 SHALL 由未参与修复的另一 Agent 复跑后才能标记为通过；修复者自己的复跑 SHALL 只记为中间态

### Requirement: 归约只采信规范 schema 的证据行

四态归约的存在目的是**回答平台此刻的真实状态**，不是产生可跨轮对比的指标。因此归约规则 SHALL 可随发现的缺陷修正，且每次修正 SHALL 写明"修正了什么错误"。

归约 SHALL 只采信符合证据模板的规范行；不符合者 SHALL 被跳过并计数上报，SHALL NOT 与规范行等价地覆盖既有结论。

#### Scenario: 非规范行不参与归约

- **WHEN** 一个证据行缺少模板必备字段（`schema_version` / `record_kind` / `run_id` / `completed_at`），或使用不同的键名（如大写的 `HTTP`）
- **THEN** 该行 SHALL NOT 覆盖同一 ID 的规范结论，且归约 SHALL 报告被跳过与受影响的 ID 清单

#### Scenario: 并列排序键不产生不确定顺序

- **WHEN** 多个 overlay 文件的修改时间相同
- **THEN** 归约 SHALL 使用包含文件名的确定性次序，SHALL NOT 依赖修改时间单独排序

#### Scenario: 无证据的 ID 不得被静默省略

- **WHEN** 一个矩阵 ID 在底稿与所有 overlay 中都没有规范行
- **THEN** 该 ID SHALL 被报告为无证据，SHALL NOT 从分母中消失

### Requirement: 验收卡片不得写死已过期的阻塞理由

验收实现的阻塞判定 SHALL 由当场探针得出（真实请求状态、真实数据计数、真实 DOM 读取），SHALL NOT 以硬编码的前置描述替代。

判定 SHALL 与矩阵卡片正文的四态定义一致；当实现发生变化而其行为仍正确时，SHALL 修正判定而不是把正确的行为记为失败。

#### Scenario: 前置已满足时不得继续记阻塞

- **WHEN** 一个 ID 曾因"DAM 侧无数据"记为阻塞，而该数据此后已存在
- **THEN** 判定 SHALL 转为执行真实业务操作并据其结果定态，SHALL NOT 继续沿用旧的阻塞理由

#### Scenario: 控件判据反映真实行为

- **WHEN** 一个预览类控件可点击、能打开弹窗并解析出真实访问地址、且能观察到对应请求
- **THEN** 该控件 SHALL 判为通过，SHALL NOT 因"它处于可点击状态"而被判为失败

#### Scenario: 可点击控件承载恒不可用文案仍判失败

- **WHEN** 控件可点击，但打开的是硬编码的不可用文案且全程无任何网络请求
- **THEN** 该控件 SHALL 判为失败，这是卡片明列的缺陷形态

#### Scenario: 禁用态须附稳定业务原因

- **WHEN** 控件为禁用只读态
- **THEN** 判定 SHALL 要求页面给出稳定的业务原因文案；无原因时 SHALL 判为失败

### Requirement: 每个矩阵 ID 都有可执行的取证 spec

每个在册矩阵 ID SHALL 有对应的可执行取证路径，以便其四态值有当轮依据而非只能来自历史行。缺失者 SHALL 补写取证 spec 后方可判态，且补写的断言 SHALL 与该 ID 卡片正文的目标与反例一致；在任何 spec 覆盖该 ID 之前，其四态值 SHALL NOT 被采信为当前状态。

#### Scenario: 缺失 spec 的 ID 必须补齐

- **WHEN** 一个在册 ID 在 `frontend/tests/**` 中无任何覆盖
- **THEN** SHALL 补写取证 spec，其断言 SHALL 对齐卡片正文的目标与反例

#### Scenario: 重取证据后追加规范行

- **WHEN** 一个此前只能依赖历史行的 ID 被重新取证
- **THEN** 结果 SHALL 作为规范行追加进机器证据文件，使该 ID 的四态值有当轮依据
