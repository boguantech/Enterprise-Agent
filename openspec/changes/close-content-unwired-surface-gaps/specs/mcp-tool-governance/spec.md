## ADDED Requirements

### Requirement: MCP 入口在浏览器验收入口可达

MCP Streamable HTTP 端点 SHALL 在浏览器验收入口暴露，使同源客户端可完成协议协商与工具调用。入口 SHALL NOT 因架构为前后端分服务而丢失该端点。

暴露方式 SHALL 复用服务端既有挂载点，SHALL NOT 为迁就入口而改变服务端的路由形状 —— 既有 MCP 客户端的接入地址不得因本项失效。

#### Scenario: 同源入口可达且鉴权生效

- **WHEN** 客户端向浏览器验收入口的 MCP 端点发起协议请求
- **THEN** 入口 SHALL 返回服务端的鉴权响应，SHALL NOT 返回入口层的未找到

#### Scenario: 服务端挂载点不被改动

- **WHEN** 为入口补充转发
- **THEN** 服务端的 MCP 挂载路径 SHALL 保持不变，既有客户端无需改配置

#### Scenario: 未授权请求不泄露工具清单

- **WHEN** 无有效凭据的请求到达 MCP 入口
- **THEN** 该请求 SHALL 被拒绝，SHALL NOT 返回工具清单或任何工具执行结果
