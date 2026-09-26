## ADDED Requirements

### Requirement: Database facts have one documented owner
每个纳入范围的底表 MUST 明确运行时读取方、事实唯一性、文档依据以及处置状态；无法证明读取方的表 MUST 标记为待证，不得仅因 seed 写入而删除。

#### Scenario: Table review is reproducible
- **WHEN** 审计人员检查一张 Content 或 DAM 底表
- **THEN** 评审记录同时列出 FK、触发器/函数/视图、代码读取引用和 seed-only 状态，并给出 P0–P3 级别或待证结论

### Requirement: Staging and configuration do not create shadow facts
任务 staging 表、正式资源表、配置表和场景绑定表 MUST 各自拥有明确唯一事实；迁移期间 MUST 禁止无契约双写，并 MUST 提供 expand/contract、回读和一致性验证路径。

#### Scenario: Upload staging converges to media fact
- **WHEN** UploadTask 被 confirm 为 ready
- **THEN** MediaFile 成为可消费素材唯一事实，任务仅保留状态、幂等、租约和正式记录引用

#### Scenario: Scene configuration has one write owner
- **WHEN** 系统写入一个 scene/provider 绑定
- **THEN** 只有选定的 canonical scene 配置表被写入，旧表在迁移窗口内只读
