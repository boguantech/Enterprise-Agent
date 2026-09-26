# Tasks — Web 端页面与状态清单取证

> 执行口径见 `docs/playbook/web-surface-state-inventory.md`。P0/P1 由本轮主 Agent 交付；P2/P3/P4 派子 Agent。
> 本轮（R1：只交计划不动手）勾选的只有 P0 的已实测项与清单建立本身。

## 0. 口径与前置

- [x] 0.1 记录用户四条裁决（R1 只交计划 / R2 清单+状态+截图+vision 判读 / R3 独立于矩阵 / R4 只做 Web 桌面）。
- [x] 0.2 建立 25 路由普查表与 215 条状态清单（`docs/playbook/web-surface-state-inventory.md` §2/§4）。
- [x] 0.3 裁决底稿 §8 的 T1~T6 六项待澄清（R5~R10），结果已写回底稿 §0/§8。**无遗留待澄清项。**
- [x] 0.4 按 R10 删除 5 个空目录残留（`/content/offers/[id]/{assets,brandkit,knowledge,memory,strategy}`），两个 `page.tsx` 完好，零行为影响。

## 1. P0 环境与解耦（取证前提）

- [x] 1.1 实测栈健康：9 服务 healthy、`/login` 200、同源 rewrite 200、`8001/health`、`8002/health` 全通过。
- [x] 1.2 实测门禁：`golden_seed verify` = ready / 7 users / `orphan_task_runs=0` / `stalled_task_runs=0`。
- [x] 1.3 实测 `demo-seed verify` = `ok:true` / `problems:[]`，两 Workspace 各 21 media。
- [x] 1.4 建立可复用 seed 数据表（§1.3），含 2 个动态详情 ID。
- [ ] 1.5 **按 R5 起独立 compose project**：`-p <name>` 全栈隔离（独立 pg 卷 / MinIO / 端口段），重新跑 `golden_seed build` + `demo-seed build`；主栈全程只读。
- [ ] 1.6 记录 revision 与漂移指纹：容器 `StartedAt` + 5 个高风险文件（`scripts/golden_seed.py`、`app/api/router.py`、`app/api/tts.py`、`app/scripts/demo_seed.py`、`app/scripts/demo_finished_video.py`）的 md5，写入每轮证据头。
- [ ] 1.7 确认 Docker daemon 在线（17:26 实测掉线过一次）与 frontend 镜像无漂移（`frontend/src` 编辑时间早于镜像构建时间）。
- [ ] 1.8 按 R6 预热**全 7 身份**的 `storageState`，分两个 60s 窗口执行以避开 5 次/60 秒/IP 限流；一个身份一个 run 只登录一次。
- [ ] 1.9 隔离栈内构造空态：优先天然空筛选组合或独立工作区；**不得直写库造状态**。轮次结束 `docker compose -p <name> down -v`，并确认主栈未受影响。

## 2. P1 夹具补齐（状态级驱动）

- [ ] 2.1 扩展 `frontend/tests/page-census-screenshots.spec.ts`：从"路由循环"改为"状态条目循环"，状态 ID 直接作为截图名。
- [ ] 2.2 实现交互原语：点按钮 / 展开手风琴 / 切 Tab / 开合抽屉与弹窗 / 翻页 / 切换筛选排序 / 切换视图。
- [ ] 2.3 实现表单原语：填文字（F1）、上传图片文件（F2）、触发校验失败（F3）、灌入超长文本（F4）。
- [ ] 2.4 实现状态原语：加载中（延迟路由响应，不造假数据）、空态（选天然为空的筛选组合）、失败态（route abort 拦截只读）、禁用/只读（按身份）。
- [ ] 2.5 实现身份切换：多身份上下文复用同一 `storageState`，禁止逐条目登录。
- [ ] 2.6 sidecar 扩展：每条状态记录 `hits`（空态文案、错误文案）、控件禁用计数、颜色采样点、截图路径。
- [ ] 2.7 证据头写入 revision、容器启动时间、文件指纹、入口 URL（D9 固定 3005）。
- [ ] 2.8 显式排除 Next.js 预取的 `_rsc=…` `ERR_ABORTED`，避免误报为请求失败（底稿 §7 第 1 条）。

## 3. P2 逐状态取证（215 条，桌面 1440×900）

按底稿 §4 的 20 个分区切分，每区独立截图目录与 sidecar，禁止两个 Agent 写同一文件。

- [ ] 3.1 公开面 + 设置（`ROOT/LOGIN/SET`，21 条）
- [ ] 3.2 内容工坊 + 商品列表（`WORK/OFFER-01~05`，14 条）
- [ ] 3.3 商品详情 + 品牌（`OFFER-06~18`/`BRAND`，20 条）
- [ ] 3.4 知识库 + AI 助手（`KNOW/ASSIST`，20 条）
- [ ] 3.5 达人 + 成效 + 策略仿真（`KOL/REPORT/SIM`，22 条）
- [ ] 3.6 发布中心 + 图片创作（`PUBLISH/IMAGE`，21 条）
- [ ] 3.7 创作工具三页（`TOPIC/ARTICLE/SCRIPT`，27 条）
- [ ] 3.8 退场页 + 壳层（`PROP/VID/SHELL`，16 条）
- [ ] 3.9 素材中台（`DAM`，16 条）
- [ ] 3.10 DAM 三页（`DSCRIPT/DVID/DAUD`，26 条）
- [ ] 3.11 账号管理（`ADMIN`，12 条）
- [ ] 3.12 动态详情两路由补截（`/content/offers/<id>`、`/content/brands/<id>`）
- [ ] 3.13 每条状态写一行 sidecar；缺席状态必须写明"因何不可达"，不得静默跳过。
- [ ] 3.14 按 R8 为每条状态标注「可折算矩阵 ID」列（无对应则留空），供后续一键折算。

## 4. P3 判读（单轨：识图 API；独立于 P2，禁止自证）

> **方法已按 R11（2026-09-21）收敛为单轨：改用识图 API**（DeepSeek `deepseek-v4-flash`）。
> 原 DOM 度量 / OCR / 视觉三轨作废；DOM sidecar 降为旁证。可用性已验证，见底稿 §9.1 结论四。

- [ ] 4.0 准备批量脚本 `%TEMP%ision-judge.py`（每次一张图，输出 JSONL：`shot`/`verdict`/`usage`）；**key 只从进程环境读取**，禁止写入命令行、脚本、报告或仓库。
- [ ] 4.1 跑 `desktop-*.png` 全量 23 张，产出 `output/screenshots/<日期>/vision-judge.jsonl`。
- [ ] 4.2 提示词纪律：只报可确证内容；**无法辨认必须明说，禁止猜测**；没发现问题必须明确说「未发现」。
- [ ] 4.3 **客观**缺陷：元素重叠、文字截断/被裁切、对齐错乱、间距明显不均、对比度过低、空态缺失；每条给位置与严重度。
- [ ] 4.4 **主观**意见：美观与工整度，仅在有明显问题时给出并标注「主观」（按 R7 只登高严重度，中低归入「改进建议」）。
- [ ] 4.5 交叉核对 DOM sidecar（`census-*.json`）确认页面身份与文案一致；**sidecar 是旁证，不是主判据**。
- [ ] 4.6 对已知项做一致性核对，避免重复上报：`ISSUE-20260920-047`（assistant SSE）、`051`（`/uploads/*` 404）、`049`（`image-jobs/brief` 500）、`050`（BRAND-05）、`043`（`credential_keys`）。
- [ ] 4.7 注入态（route abort / 隔离栈构造）标注「人为注入，非真实故障」。
- [ ] 4.8 每条给：截图文件名、状态 ID、位置、类别（客观/主观）、严重度、复现步骤、最小修复建议、可折算矩阵 ID。

## 5. P4 汇总交付

- [ ] 5.1 页面清单表（路由、标题、可见组件、主要字段、截图名）——25 行，覆盖全部。
- [ ] 5.2 状态清单（215 条 × 截图 × 判定）。
- [ ] 5.3 缺陷清单（含严重度排序与最小修复建议）。
- [ ] 5.4 报告落 `output/screenshots/<日期>/` 旁的 Markdown，并在 `docs/playbook/` 留索引。
- [ ] 5.5 复核计数：已取证/未取证/不可达 三类的和必须等于 215，差值须解释。

## 6. 验证

- [ ] 6.1 `node --test frontend/tests/*.test.mjs` 与 `pnpm --dir frontend typecheck` 保持绿（夹具改动不得破坏既有静态合同）。
- [ ] 6.1b 删除空目录后复跑 `pnpm --dir frontend build`，确认路由树无回归（空目录本不生成路由，预期零差异）。
- [ ] 6.2 夹具为只读：除上传/表单类明确标注的写操作外，不产生持久对象；确需写操作时创建后清理并复读 DELETE→404、DB 计数为 0。
- [ ] 6.3 截图与 sidecar 不进 git（`/output/` 已 gitignore）；仓库内只留文档与夹具代码。
