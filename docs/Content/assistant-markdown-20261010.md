# AI 助手 Markdown 渲染

目标：同一助手正文在流式生成、完成和历史回读时使用 CommonMark + GFM 解析；用户消息继续按原文展示。复用 `react-markdown` 和 `remark-gfm`，不修改后端、请求层和消息存储。

范围：标题、段落、强调、列表、引用、分隔线、链接、图片、行内/围栏代码、表格、删除线和任务列表。原始 HTML 不执行；链接沿用解析器默认协议过滤。代码块保留空格和换行，宽表格/长代码在消息内滚动。

测试边界：在既有 `assistant-pi-memory-static.test.mjs` 中增加实际组件渲染测试函数，断言 HTML 语义、原始 HTML/危险链接处理和未闭合围栏。浏览器验收分别记录明确标记的 mock 语法样本和真实 Cookie/模型回复，mock 不计真实联调通过。

| 检查项 | 角色 | 结果 | 备注 |
|---|---|---|---|
| TDD | 开发 | 首轮源码接线红→绿 | 后续增加实际输出断言 |
| 本地构建 | 开发 | 通过 | TypeScript、目标 ESLint、26 路由生产构建 |
| 本地截图 | 全局管理员 mock | 已获取 | `output/playwright/assistant-markdown-before.png` 与 `assistant-markdown-after.png`；首轮 before 为 DOM 还原，仅用于布局对照 |
| ECS 发布及在线真实回读 | 全局管理员 | 待验证 | 使用现行 Podman/systemd 配置 |
