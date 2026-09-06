# assistant-runtime-observability Specification

## Purpose

Canonical Assistant trace propagation, redaction and observability evidence requirements.

## Requirements

### Requirement: Assistant 全链路传播同一 trace context

系统 SHALL 在浏览器请求、Python Assistant API、Node PI turn、Python 模型网关、MCP tool call、唯一 handler 与现有领域服务/TaskRun 之间传播兼容 OpenTelemetry 的 trace context。

#### Scenario: 带工具的完整 turn
- **WHEN** 一个 Assistant turn 调用 read 工具并在确认后创建 ImageJob 或 Creation
- **THEN** 浏览器请求、PI 事件、模型调用、MCP 调用和最终业务对象/TaskRun 日志 SHALL 可通过同一 trace_id 关联

#### Scenario: 异步任务继续执行
- **WHEN** 已确认工具创建现有 TaskRun 并由 worker 异步消费
- **THEN** TaskRun params 或安全关联字段 SHALL 保留父 trace context，worker SHALL 创建关联 span 而不是无关的新链路

### Requirement: Trace 与日志必须脱敏

可观测链路 MUST NOT 默认记录 provider 密钥、MCP 原始 token、委托 JWT、cookie、完整原始 prompt、完整工具 payload、跨租户原始标识或敏感业务正文。系统 SHALL 记录工具名、风险组、状态、耗时、模型、token 用量和安全对象引用。

#### Scenario: 模型或工具失败
- **WHEN** provider、MCP 或领域服务返回错误
- **THEN** 日志与 span SHALL 记录 trace_id、稳定错误类别和脱敏摘要，浏览器 SHALL 收到业务化错误，敏感凭据 MUST NOT 出现在响应、普通日志或 DOM

### Requirement: 本期只交付采集基础设施与功能证据

本 change SHALL 完成 trace 采集接口、关联字段和功能/安全验证，但 MUST NOT 把回答有据率、工具选择率、延迟或成本数值阈值作为完成条件，也 MUST NOT 在本 change 合成 benchmark 数据集。

#### Scenario: 完成验收
- **WHEN** 自动化、真实容器和浏览器验收完成
- **THEN** 验收 SHALL 证明 trace 可关联真实 turn 与工具执行，并记录可供后续 benchmark change 使用的数据形态；没有质量数值阈值 MUST NOT 被误写为已经达到质量目标
