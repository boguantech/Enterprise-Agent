# 统一内容中台前端开发纪律与 Agent 协作指南 (AGENTS.md)

为了保证统一内容中台前端项目的代码健壮性、架构一致性以及多 Agent 协作开发效率，请所有在此工程上工作的 Agent 及开发者严格遵守以下工作纪律：

---

## 1. 包与依赖管理纪律

- **唯一包管理器**：本项目强制使用 **pnpm**。禁止在项目任何地方执行 `npm` 或 `yarn` 命令，避免产生 `package-lock.json` 或 `yarn.lock` 导致版本冲突。
- **本地开发依赖同步**：
  在 `frontend` 目录下，若因根目录 monorepo 工作区产生依赖冲突，请使用以下命令独立安装本地依赖：
  ```bash
  pnpm install --ignore-workspace
  ```
- **本地预览拉起**：
  在 `frontend` 目录下运行开发服务器：
  ```bash
  pnpm dev
  ```
  在部署或验证时运行构建：
  ```bash
  pnpm build
  ```

---

## 2. 样式与设计系统规范 (Corporate Clean)

- **技术栈**：项目采用 **Tailwind CSS v4** + **shadcn/ui**。
- **配置防漂移**：
  Tailwind v4 **没有** `tailwind.config.js`，所有的色彩主题、字体、圆角和阴影配置统一维护在 [globals.css](file:///c:/Users/24965/Desktop/reset/frontend/src/app/globals.css) 的 `@theme` 指令中。禁止新建任何独立的配置文件。
- **设计风格约束**：
  严格遵循「**企业简洁风 (Corporate Clean)**」：
  - 主色为企业蓝 (`#1e40af`)，背景色为温润灰白 (`#f8fafc`)。
  - 卡片必须包含 `bg-white rounded-xl border border-slate-200 shadow-sm`。
  - 交互元素在 hover / focus / active 状态下必须提供平滑的高亮反馈。

---

## 3. 网络请求与 Content Cookie 鉴权纪律

- **统一请求层**：
  所有与后端的 API 交互必须通过 [request.ts](file:///c:/Users/24965/Desktop/reset/frontend/src/lib/request.ts) 中暴露的 Axios 实例（`damApi` 或 `contentApi`），禁止使用未经拦截器包装的原生 `fetch` 或自建 Axios 实例。
- **统一 Content Cookie**：
  浏览器仅使用 Content HttpOnly Cookie。现有 `damApi` 经 Content `dam-proxy` 访问 DAM，服务 HMAC 仅在后端使用；不得在 localStorage 保存或向 DAM 发送 bearer/token。401 由既有拦截器处理并引导重新登录。

---

## 4. 路由与外壳布局纪律

- **路由模式**：采用 **Next.js App Router**。
- **外壳注入**：
  核心业务系统路由全部归于 `(dashboard)` 路由组内，由 [layout.tsx](file:///c:/Users/24965/Desktop/reset/frontend/src/app/(dashboard)/layout.tsx) 承载统一的全局侧边栏和顶栏。
- **设置页不暴露规范**：
  系统设置页面 [page.tsx](file:///c:/Users/24965/Desktop/reset/frontend/src/app/(dashboard)/settings/page.tsx) **绝对不可暴露在左侧导航栏**中，也**不可暴露在通用大盘/其它父页面内**。必须且只能由用户点击顶部导航栏右上角的“用户头像 - 设置”菜单打开。
- **业务代码物理落位**：
  - DAM 相关新页面必须落位在 `(dashboard)/dam/` 下。
  - Content 相关新页面必须落位在 `(dashboard)/content/` 下。

---

## 5. 状态管理纪律

- **全局状态库**：
  跨组件与页面的全局状态（例如当前 Workspace 选择、侧边栏开闭状态等）统一在 [store.ts](file:///c:/Users/24965/Desktop/reset/frontend/src/lib/store.ts) 中使用 **Zustand** 进行管理。
- **状态修改禁令**：
  禁止随意引入 MobX、Redux 等其它外部状态库，以保持前端工程的纯净。
