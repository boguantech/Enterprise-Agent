## 1. Documentation

- [x] 1.1 记录环境变量投影、Oransim 源码边界和双 Provider 事实源冲突。
- [x] 1.2 固定公开健康 API与设置页 UI 两个验收缝。

## 2. Runtime And Provider TDD

- [x] 2.1 RED：Oransim 健康接口必须返回真实进程内存与处理中请求数。
- [x] 2.2 GREEN：实现最小线程安全计数与 RSS 读取，Content 继续原样代理。
- [x] 2.3 RED：场景覆盖选择的 Provider/模型必须进入真实 `/api/predict`，且凭证不落入 TaskRun 或结果。
- [x] 2.4 GREEN：实现 Content 场景解析和 Oransim 请求级 Provider 上下文，删除无效 `llm_config_id` 运行消费。

## 3. Settings UI TDD

- [x] 3.1 RED：设置页不得显示精简版面、内部 key、环境变量投影和独立 Provider 决策引擎。
- [x] 3.2 GREEN：合并场景选择器、统一单行溢出组件、增加说明组件并压平发布配置层级。
- [x] 3.3 RED/GREEN：锁定桌面与窄屏无横向溢出、标签单行、真实指标和能力状态交互。

## 4. Verification

- [x] 4.1 运行 Oransim 与 Content 定向测试、前端静态测试和 typecheck/build。
- [x] 4.2 重建并启动当前 Content stack，真实浏览器点击 `/settings` 桌面与窄屏。
- [x] 4.3 更新浏览器验收表和本 change 证据，保留未解除的外部阻塞。

## 2026-08-28 审计问题 2 分摊收口

- [ ] [问题2][FE-CONTRACT-02] 修复 Settings runtime routing 静态合同与拒绝态，复用现有 settings API/SWR，不改 request core；独立验收：`node --test frontend/tests/settings-wiring-static.test.mjs frontend/tests/settings-oransim-runtime-routing-static.test.mjs`、`pnpm --dir frontend typecheck`、`pnpm --dir frontend build`、真实 Cookie 桌面/窄屏回放。四态：implemented partial / tested blocked / verified blocked。
