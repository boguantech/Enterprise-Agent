# 设置页 Oransim 运行态路由验收证据

> 执行日期：2026-08-03  
> 范围：`fix-content-settings-oransim-runtime-routing`；只证明 Content 设置页、公开健康链与请求级 Provider 覆盖，不扩大为发布平台外部能力验收。

## 1. 设计基准与页面差异

- 参照老前端 `C:\Users\24965\Desktop\openlucid-dev\frontend\setting.html` 的固定设置导航、白底圆角卡片、蓝色选中态、紧凑信息层级与 0.15s 交互过渡。
- 新设置页保留现有品牌、八个设置域和全部真实 API 接线；移除无实际效果的“精简版面”、内部 scene key、环境变量投影和第二套 Provider 决策控件。
- 场景覆盖收敛为单一选择器；Oransim 面板显示真实进程内存与在途预测数；发布配置减少嵌套卡片；窄屏设置导航保持单行、局部滚动，不制造 document 横向溢出。

## 2. 自动化结果

| 范围 | 命令/证据 | 结果 |
| --- | --- | --- |
| Oransim 请求级路由与健康指标 | `python -m pytest tests/test_smoke.py -q -k "public_health_reports_real_process_runtime_metrics or predict_request_provider_override_is_request_scoped"` | 2 passed |
| Content 健康代理与策略仿真 | 同一 API 镜像的一次性测试容器，只读挂载仓库后运行 `test_oransim_runtime_routing.py`、`test_strategy_simulation_roi_v2.py` | 32 passed；仅只读 pytest cache warning |
| 前端静态门禁 | `node --test` 运行 settings runtime、settings wiring、select placeholder 三个定向文件 | 13 passed |
| 前端 typecheck/build | `pnpm typecheck`；`pnpm build` | 均通过；26 routes 构建完成 |
| 本 change 浏览器验收 | `ACCEPTANCE_BASE_URL=http://127.0.0.1:18081 pnpm exec playwright test tests/settings-oransim-runtime-routing-acceptance.spec.ts` | 1 passed，内部覆盖 1440×900 与 390×800 |
| 既有设置页回归 | `... playwright test tests/browser-acceptance.spec.ts --grep '设置页 /settings'` | 7 passed |

## 3. 真实运行证据

- Compose 已执行 `up -d --build api oransim frontend nginx`；API、Oransim、frontend 均 healthy，Nginx 正常提供 `http://127.0.0.1:18081`。
- Oransim `/api/health` 与 Content `/health/oransim` 均返回 `status=ok`；本轮捕获 `process_memory_bytes=308776960`、`inflight_predictions=0`。
- 登录后 capability 证据写入 `output/playwright/settings-oransim-runtime.json`；桌面和窄屏截图分别为 `output/playwright/settings-oransim-runtime-desktop.png`、`output/playwright/settings-oransim-runtime-narrow.png`。
- 两个视口均验证无 document 横向溢出、标签单行、统一场景选择器可聚焦、说明 tooltip 可通过 focus 显示、能力摘要来自真实 API。

## 4. 保留限制

- 当前 `draft_polling_enabled=false`、`metrics_pull_enabled=false`、`wechatsync_bridge_configured=false`；这些是运行配置或外部桥接限制，本 change 不补模拟成功、不修改后端接线。
- 老前端本机页面可从 `http://127.0.0.1:8081/setting.html` 读取；in-app Browser 对 localhost 返回 `ERR_BLOCKED_BY_CLIENT`，因此基准提取以同一运行页面 HTML 与源码为准，最终新页面验收改用本机 Playwright 真浏览器。

## 2026-08-30 当前 revision 复核

- 修复 `frontend/tests/settings-oransim-runtime-routing-acceptance.spec.ts` 的 Workspace 菜单定位：限定 `aside` 下打开的工作空间菜单，并使用 `hasText` 精确业务名称，避免全页面多按钮 strict-mode 冲突；未改业务组件、API、DTO 或状态机。
- Golden super-admin 真实 HttpOnly Cookie Chromium 回放：`global-admin Cookie 回放预测设置的业务语义、继承和双 Workspace 刷新` 1 passed；覆盖 1440×900、390×800、双 Workspace 切换、保存、刷新保持、恢复继承；截图与 JSON 证据写入 `output/playwright/settings-prediction/`。
- 命令结果：`node --test frontend/tests/*.test.mjs` 196/196；`pnpm --dir frontend typecheck` 0；`pnpm --dir frontend build` 0；目标 Playwright Chromium 0；`git diff --check` 0。全量 `pnpm --dir frontend lint` 仍被既有 DAM 页面 9 个 `no-explicit-any` 错误阻塞，与本修复无关。
- 认证限制：`无权限账号...` 测试因未提供 `ACCEPTANCE_DENIED_EMAIL/PASSWORD` 保持 skipped；Firefox/WebKit、双角色/跨 Workspace 拒绝态尚未形成当前 revision 证据，任务继续保持未勾选。
