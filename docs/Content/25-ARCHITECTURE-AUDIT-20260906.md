
## 审计项 2：前端可见路由清单与 API 映射
- 页面：frontend\src\app\(dashboard)\admin\users\page.tsx；API：adminApi.createAccount, adminApi.deactivateAccount, adminApi.listAccounts, adminApi.resetPassword, adminApi.updateAccount, authApi.me, workspacesApi.list；静态链接：无
- 页面：frontend\src\app\(dashboard)\content\page.tsx；API：authApi.me, creationsApi.createReviewBatch, creationsApi.delete, creationsApi.getReviewList, creationsApi.list, creationsApi.submitReviewList, kolsApi.listProfiles, offersApi.list, publishApi.getDamIntegrationStatus, publishApi.listJobs；静态链接：/content/publish
- 页面：frontend\src\app\(dashboard)\content\article\page.tsx；API：无直接 API；静态链接：/content/publish
- 页面：frontend\src\app\(dashboard)\content\assistant\page.tsx；API：assistantApi.acceptMemory, assistantApi.cancelAction, assistantApi.confirmAction, assistantApi.createThread, assistantApi.deleteMemory, assistantApi.deleteThread, assistantApi.listMemories, assistantApi.listMessages, assistantApi.listRoles, assistantApi.listThreads, assistantApi.rejectMemory, assistantApi.streamMessage, assistantApi.updateMemory, assistantApi.updateThread, authApi.me；静态链接：/content/publish
- 页面：frontend\src\app\(dashboard)\content\brands\page.tsx；API：authApi.me, brandsApi.colors, brandsApi.create, brandsApi.fonts, brandsApi.listForWorkspace；静态链接：/content/publish
- 页面：frontend\src\app\(dashboard)\content\brands\[id]\page.tsx；API：authApi.me, brandsApi.colors, brandsApi.create, brandsApi.fonts, brandsApi.listForWorkspace；静态链接：/content/publish
- 页面：frontend\src\app\(dashboard)\content\image\page.tsx；API：无直接 API；静态链接：/content/publish
- 页面：frontend\src\app\(dashboard)\content\knowledge\page.tsx；API：appsApi.listKbQaStyles, appsApi.streamKbQa, authApi.me, knowledgeApi.batchUpsert, knowledgeApi.create, knowledgeApi.delete, knowledgeApi.list, offersApi.extractText, offersApi.inferPersistedKnowledge, offersApi.list；静态链接：/content/publish
- 页面：frontend\src\app\(dashboard)\content\kols\page.tsx；API：authApi.me, kolsApi.createProfile, kolsApi.createRelation, kolsApi.deleteProfile, kolsApi.deleteRelation, kolsApi.listProfiles, kolsApi.listRelations, kolsApi.updateProfile, kolsApi.updateRelation；静态链接：/content/publish
- 页面：frontend\src\app\(dashboard)\content\offers\page.tsx；API：authApi.me, brandsApi.create, brandsApi.list, offersApi.completenessScores, offersApi.createWithKnowledge, offersApi.delete, offersApi.extractText, offersApi.list, offersApi.logos, offersApi.streamInferOfferKnowledge, offersApi.toKnowledgeItems；静态链接：/content/knowledge
- 页面：frontend\src\app\(dashboard)\content\offers\[id]\page.tsx；API：authApi.me, brandsApi.create, brandsApi.list, offersApi.completenessScores, offersApi.createWithKnowledge, offersApi.delete, offersApi.extractText, offersApi.list, offersApi.logos, offersApi.streamInferOfferKnowledge, offersApi.toKnowledgeItems；静态链接：/content/knowledge
- 页面：frontend\src\app\(dashboard)\content\proposals\page.tsx；API：authApi.me；静态链接：/content
- 页面：frontend\src\app\(dashboard)\content\publish\page.tsx；API：assetsApi.list, assetsApi.listSourceMedia, assetsApi.referenceMedia, authApi.me, creationsApi.list, publishApi.confirmJobSent, publishApi.createJobFromFinishedVideo, publishApi.getDamIntegrationStatus, publishApi.getExecutorCapabilities, publishApi.getExecutorJob, publishApi.getMetricsCatalog, publishApi.listFinishedVideos, publishApi.listJobs, publishApi.listPlatformAccounts, publishApi.loginPlatformAccount, publishApi.submitExecutorJob, publishApi.updateJobMetrics；静态链接：/content
- 页面：frontend\src\app\(dashboard)\content\reports\page.tsx；API：authApi.me, creationsApi.get, publishApi.getMetricsCatalog, reportsApi.predictionVsActual, strategyUnitsApi.create, strategyUnitsApi.list, strategyUnitsApi.update；静态链接：/content
- 页面：frontend\src\app\(dashboard)\content\script\page.tsx；API：无直接 API；静态链接：/content
- 页面：frontend\src\app\(dashboard)\content\strategy-simulations\page.tsx；API：creationsApi.list, offersApi.list, strategySimulationsApi.createReview, strategySimulationsApi.learningStatus, strategySimulationsApi.listReviews, strategySimulationsApi.rankedCreations；静态链接：/content
- 页面：frontend\src\app\(dashboard)\content\topic\page.tsx；API：无直接 API；静态链接：/content
- 页面：frontend\src\app\(dashboard)\content\videos\page.tsx；API：无直接 API；静态链接：/content
- 页面：frontend\src\app\(dashboard)\dam\page.tsx；API：无直接 API；静态链接：/content
- 页面：frontend\src\app\(dashboard)\dam\audits\page.tsx；API：无直接 API；静态链接：/content
- 页面：frontend\src\app\(dashboard)\dam\scripts\page.tsx；API：无直接 API；静态链接：/content
- 页面：frontend\src\app\(dashboard)\dam\videos\page.tsx；API：无直接 API；静态链接：/content
- 页面：frontend\src\app\(dashboard)\settings\page.tsx；API：publishApi.checkChannel, publishApi.createChannel, publishApi.createPlatformAccount, publishApi.deleteChannel, publishApi.deletePlatformAccount, publishApi.disablePlatformAccount, publishApi.enablePlatformAccount, publishApi.getExecutorCapabilities, publishApi.getFeishuConfig, publishApi.getPlatformAccountTask, publishApi.listApprovals, publishApi.listChannels, publishApi.listPlatformAccounts, publishApi.loginPlatformAccount, publishApi.probeBrowserGateway, publishApi.saveFeishuConfig, publishApi.updateChannel, publishApi.updatePlatformAccount, publishApi.verifyPlatformAccount, settingsApi.activateLLM, settingsApi.clearWorkspacePrediction, settingsApi.createLLM, settingsApi.createMcpToken, settingsApi.deleteLLM, settingsApi.deleteMcpToken, settingsApi.fetchModels, settingsApi.getLLMModels, settingsApi.getScenes, settingsApi.getWorkspacePrediction, settingsApi.listLLM, settingsApi.listMcpTokens, settingsApi.updateLLM, settingsApi.updateScenes, settingsApi.updateWorkspacePrediction, settingsApi.validateLLM, workspacesApi.list；静态链接：/content
- 证据：逐页读取 page.tsx；API 调用通过 frontend/src/lib/api/* 或 request 层。
- 待确认：页面展示语义、后端响应对象与数据库事实需继续按页面逐项展开。

## 审计项 2 修订：路由扫描事实
- 可见 page.tsx 数量：23
- frontend\src\app\(dashboard)\admin\users\page.tsx -> adminApi.createAccount, adminApi.deactivateAccount, adminApi.listAccounts, adminApi.resetPassword, adminApi.updateAccount, authApi.me, workspacesApi.list
- frontend\src\app\(dashboard)\content\page.tsx -> authApi.me, creationsApi.createReviewBatch, creationsApi.delete, creationsApi.getReviewList, creationsApi.list, creationsApi.submitReviewList, kolsApi.listProfiles, offersApi.list, publishApi.getDamIntegrationStatus, publishApi.listJobs
- frontend\src\app\(dashboard)\content\article\page.tsx -> 无直接 Api 符号
- frontend\src\app\(dashboard)\content\assistant\page.tsx -> assistantApi.acceptMemory, assistantApi.cancelAction, assistantApi.confirmAction, assistantApi.createThread, assistantApi.deleteMemory, assistantApi.deleteThread, assistantApi.listMemories, assistantApi.listMessages, assistantApi.listRoles, assistantApi.listThreads, assistantApi.rejectMemory, assistantApi.streamMessage, assistantApi.updateMemory, assistantApi.updateThread, authApi.me
- frontend\src\app\(dashboard)\content\brands\page.tsx -> authApi.me, brandsApi.colors, brandsApi.create, brandsApi.fonts, brandsApi.listForWorkspace
- frontend\src\app\(dashboard)\content\brands\[id]\page.tsx -> brandsApi.assetFileUrl, brandsApi.assetLinks, brandsApi.cancelVoiceSuggestionJob, brandsApi.colors, brandsApi.createAssetLink, brandsApi.createColor, brandsApi.createFont, brandsApi.createVoiceSuggestionJob, brandsApi.deleteAssetLink, brandsApi.deleteColor, brandsApi.fonts, brandsApi.get, brandsApi.update, brandsApi.updateColor, brandsApi.updateFont, brandsApi.uploadAsset
- frontend\src\app\(dashboard)\content\image\page.tsx -> 无直接 Api 符号
- frontend\src\app\(dashboard)\content\knowledge\page.tsx -> appsApi.listKbQaStyles, appsApi.streamKbQa, authApi.me, knowledgeApi.batchUpsert, knowledgeApi.create, knowledgeApi.delete, knowledgeApi.list, offersApi.extractText, offersApi.inferPersistedKnowledge, offersApi.list
- frontend\src\app\(dashboard)\content\kols\page.tsx -> authApi.me, kolsApi.createProfile, kolsApi.createRelation, kolsApi.deleteProfile, kolsApi.deleteRelation, kolsApi.listProfiles, kolsApi.listRelations, kolsApi.updateProfile, kolsApi.updateRelation
- frontend\src\app\(dashboard)\content\offers\page.tsx -> authApi.me, brandsApi.create, brandsApi.list, offersApi.completenessScores, offersApi.createWithKnowledge, offersApi.delete, offersApi.extractText, offersApi.list, offersApi.logos, offersApi.streamInferOfferKnowledge, offersApi.toKnowledgeItems
- frontend\src\app\(dashboard)\content\offers\[id]\page.tsx -> assetsApi.copy, assetsApi.delete, assetsApi.parse, assetsApi.processingJobs, assetsApi.search, assetsApi.slices, assetsApi.tagAnalytics, assetsApi.update, assetsApi.upload, brandsApi.assetFileUrl, brandsApi.assetLinks, brandsApi.colors, brandsApi.fonts, brandsApi.list, knowledgeApi.create, knowledgeApi.delete, memoriesApi.create, memoriesApi.delete, memoriesApi.forOffer, memoriesApi.list, memoriesApi.update, offersApi.consumptionSummary, offersApi.context, offersApi.coverageReview, offersApi.get, offersApi.inferPersistedKnowledge, offersApi.update, strategyUnitsApi.create, strategyUnitsApi.createAssetLink, strategyUnitsApi.createKnowledgeLink, strategyUnitsApi.delete, strategyUnitsApi.deleteAssetLink, strategyUnitsApi.deleteKnowledgeLink, strategyUnitsApi.generateTopics, strategyUnitsApi.list, strategyUnitsApi.listAssetLinks, strategyUnitsApi.listKnowledgeLinks, strategyUnitsApi.recommendedAssets, strategyUnitsApi.recommendedKnowledge, strategyUnitsApi.reviewCoverage, strategyUnitsApi.update
- frontend\src\app\(dashboard)\content\proposals\page.tsx -> authApi.me
- frontend\src\app\(dashboard)\content\publish\page.tsx -> assetsApi.list, assetsApi.listSourceMedia, assetsApi.referenceMedia, authApi.me, creationsApi.list, publishApi.confirmJobSent, publishApi.createJobFromFinishedVideo, publishApi.getDamIntegrationStatus, publishApi.getExecutorCapabilities, publishApi.getExecutorJob, publishApi.getMetricsCatalog, publishApi.listFinishedVideos, publishApi.listJobs, publishApi.listPlatformAccounts, publishApi.loginPlatformAccount, publishApi.submitExecutorJob, publishApi.updateJobMetrics
- frontend\src\app\(dashboard)\content\reports\page.tsx -> authApi.me, creationsApi.get, publishApi.getMetricsCatalog, reportsApi.predictionVsActual, strategyUnitsApi.create, strategyUnitsApi.list, strategyUnitsApi.update
- frontend\src\app\(dashboard)\content\script\page.tsx -> 无直接 Api 符号
- frontend\src\app\(dashboard)\content\strategy-simulations\page.tsx -> creationsApi.list, offersApi.list, strategySimulationsApi.createReview, strategySimulationsApi.learningStatus, strategySimulationsApi.listReviews, strategySimulationsApi.rankedCreations
- frontend\src\app\(dashboard)\content\topic\page.tsx -> 无直接 Api 符号
- frontend\src\app\(dashboard)\content\videos\page.tsx -> 无直接 Api 符号
- frontend\src\app\(dashboard)\dam\page.tsx -> 无直接 Api 符号
- frontend\src\app\(dashboard)\dam\audits\page.tsx -> 无直接 Api 符号
- frontend\src\app\(dashboard)\dam\scripts\page.tsx -> 无直接 Api 符号
- frontend\src\app\(dashboard)\dam\videos\page.tsx -> 无直接 Api 符号
- frontend\src\app\(dashboard)\settings\page.tsx -> publishApi.checkChannel, publishApi.createChannel, publishApi.createPlatformAccount, publishApi.deleteChannel, publishApi.deletePlatformAccount, publishApi.disablePlatformAccount, publishApi.enablePlatformAccount, publishApi.getExecutorCapabilities, publishApi.getFeishuConfig, publishApi.getPlatformAccountTask, publishApi.listApprovals, publishApi.listChannels, publishApi.listPlatformAccounts, publishApi.loginPlatformAccount, publishApi.probeBrowserGateway, publishApi.saveFeishuConfig, publishApi.updateChannel, publishApi.updatePlatformAccount, publishApi.verifyPlatformAccount, settingsApi.activateLLM, settingsApi.clearWorkspacePrediction, settingsApi.createLLM, settingsApi.createMcpToken, settingsApi.deleteLLM, settingsApi.deleteMcpToken, settingsApi.fetchModels, settingsApi.getLLMModels, settingsApi.getScenes, settingsApi.getWorkspacePrediction, settingsApi.listLLM, settingsApi.listMcpTokens, settingsApi.updateLLM, settingsApi.updateScenes, settingsApi.updateWorkspacePrediction, settingsApi.validateLLM, workspacesApi.list
- 说明：动态目录 [id] 使用 LiteralPath 读取；本项仅建立页面到 API 符号索引，未推断业务目标。

## 审计项 2：统一认证与设置访问边界

- 业务目标：统一登录后，Content/DAM 请求共享 JWT；管理型设置仅允许具备相应 Content 管理权限的真实用户访问。
- 领域模型：用户由 `User` 表承载，角色由 `content_role`、`content_enabled`、`is_active` 及 super-admin 判定组成；认证 Cookie 名为 `od_access_token`。
- 接口契约：`/api/v1/auth/signin` 写入 HttpOnly `od_access_token`；`/api/v1/auth/me` 返回角色与 Workspace 投影；设置管理路由通过 `require_admin_user` 或 `require_global_admin_user`。
- 前端展示：请求核心同时启用 `withCredentials` 与 localStorage `auth_token` Bearer；设置页读取 `/settings/*` 并按 SWR 状态渲染。
- 实际实现：后端 Cookie 与前端 Bearer 并行存在；统一 JWT 目标与代码兼容，但请求层仍保留第二传输路径。`/auth/signin` 响应 DTO 还包含 `access_token` 字段，浏览器可获得 token 明文。
- 影响：认证事实存在双传输面；Cookie-only、Bearer-only 或两者优先级未由当前代码唯一确定。若浏览器保存响应 token，凭证暴露面扩大。
- 候选方案：A. 明确统一 JWT 的唯一传输方式并删除另一条路径；B. 保留双通道但写清优先级、生命周期和撤销语义；C. 仅在内部 API token 场景允许 Bearer。
- 状态：业务与安全取舍待确认。

### 认证传输裁决（用户确认）

- 浏览器唯一认证通道：HttpOnly `od_access_token` Cookie。
- Bearer 仅限内部 API 场景。
- 登录响应不应向浏览器暴露可持久化明文 access token；前端请求层不应从 localStorage 注入浏览器业务请求。

## 审计项 3：前端可见页面与 API 符号索引

- frontend\src\app\(dashboard)\admin\users\page.tsx :: adminApi.createAccount, adminApi.deactivateAccount, adminApi.listAccounts, adminApi.resetPassword, adminApi.updateAccount, authApi.me, workspacesApi.list
- frontend\src\app\(dashboard)\content\page.tsx :: authApi.me, creationsApi.createReviewBatch, creationsApi.delete, creationsApi.getReviewList, creationsApi.list, creationsApi.submitReviewList, kolsApi.listProfiles, offersApi.list, publishApi.getDamIntegrationStatus, publishApi.listJobs
- frontend\src\app\(dashboard)\content\article\page.tsx :: 
- frontend\src\app\(dashboard)\content\assistant\page.tsx :: assistantApi.acceptMemory, assistantApi.cancelAction, assistantApi.confirmAction, assistantApi.createThread, assistantApi.deleteMemory, assistantApi.deleteThread, assistantApi.listMemories, assistantApi.listMessages, assistantApi.listRoles, assistantApi.listThreads, assistantApi.rejectMemory, assistantApi.streamMessage, assistantApi.updateMemory, assistantApi.updateThread, authApi.me
- frontend\src\app\(dashboard)\content\brands\page.tsx :: authApi.me, brandsApi.colors, brandsApi.create, brandsApi.fonts, brandsApi.listForWorkspace
- frontend\src\app\(dashboard)\content\brands\[id]\page.tsx :: authApi.me, brandsApi.colors, brandsApi.create, brandsApi.fonts, brandsApi.listForWorkspace
- frontend\src\app\(dashboard)\content\image\page.tsx :: 
- frontend\src\app\(dashboard)\content\knowledge\page.tsx :: appsApi.listKbQaStyles, appsApi.streamKbQa, authApi.me, knowledgeApi.batchUpsert, knowledgeApi.create, knowledgeApi.delete, knowledgeApi.list, offersApi.extractText, offersApi.inferPersistedKnowledge, offersApi.list
- frontend\src\app\(dashboard)\content\kols\page.tsx :: authApi.me, kolsApi.createProfile, kolsApi.createRelation, kolsApi.deleteProfile, kolsApi.deleteRelation, kolsApi.listProfiles, kolsApi.listRelations, kolsApi.updateProfile, kolsApi.updateRelation
- frontend\src\app\(dashboard)\content\offers\page.tsx :: authApi.me, brandsApi.create, brandsApi.list, offersApi.completenessScores, offersApi.createWithKnowledge, offersApi.delete, offersApi.extractText, offersApi.list, offersApi.logos, offersApi.streamInferOfferKnowledge, offersApi.toKnowledgeItems
- frontend\src\app\(dashboard)\content\offers\[id]\page.tsx :: authApi.me, brandsApi.create, brandsApi.list, offersApi.completenessScores, offersApi.createWithKnowledge, offersApi.delete, offersApi.extractText, offersApi.list, offersApi.logos, offersApi.streamInferOfferKnowledge, offersApi.toKnowledgeItems
- frontend\src\app\(dashboard)\content\proposals\page.tsx :: authApi.me
- frontend\src\app\(dashboard)\content\publish\page.tsx :: assetsApi.list, assetsApi.listSourceMedia, assetsApi.referenceMedia, authApi.me, creationsApi.list, publishApi.confirmJobSent, publishApi.createJobFromFinishedVideo, publishApi.getDamIntegrationStatus, publishApi.getExecutorCapabilities, publishApi.getExecutorJob, publishApi.getMetricsCatalog, publishApi.listFinishedVideos, publishApi.listJobs, publishApi.listPlatformAccounts, publishApi.loginPlatformAccount, publishApi.submitExecutorJob, publishApi.updateJobMetrics
- frontend\src\app\(dashboard)\content\reports\page.tsx :: authApi.me, creationsApi.get, publishApi.getMetricsCatalog, reportsApi.predictionVsActual, strategyUnitsApi.create, strategyUnitsApi.list, strategyUnitsApi.update
- frontend\src\app\(dashboard)\content\script\page.tsx :: 
- frontend\src\app\(dashboard)\content\strategy-simulations\page.tsx :: creationsApi.list, offersApi.list, strategySimulationsApi.createReview, strategySimulationsApi.learningStatus, strategySimulationsApi.listReviews, strategySimulationsApi.rankedCreations
- frontend\src\app\(dashboard)\content\topic\page.tsx :: 
- frontend\src\app\(dashboard)\content\videos\page.tsx :: 
- frontend\src\app\(dashboard)\dam\page.tsx :: 
- frontend\src\app\(dashboard)\dam\audits\page.tsx :: 
- frontend\src\app\(dashboard)\dam\scripts\page.tsx :: 
- frontend\src\app\(dashboard)\dam\videos\page.tsx :: 
- frontend\src\app\(dashboard)\settings\page.tsx :: publishApi.checkChannel, publishApi.createChannel, publishApi.createPlatformAccount, publishApi.deleteChannel, publishApi.deletePlatformAccount, publishApi.disablePlatformAccount, publishApi.enablePlatformAccount, publishApi.getExecutorCapabilities, publishApi.getFeishuConfig, publishApi.getPlatformAccountTask, publishApi.listApprovals, publishApi.listChannels, publishApi.listPlatformAccounts, publishApi.loginPlatformAccount, publishApi.probeBrowserGateway, publishApi.saveFeishuConfig, publishApi.updateChannel, publishApi.updatePlatformAccount, publishApi.verifyPlatformAccount, settingsApi.activateLLM, settingsApi.clearWorkspacePrediction, settingsApi.createLLM, settingsApi.createMcpToken, settingsApi.deleteLLM, settingsApi.deleteMcpToken, settingsApi.fetchModels, settingsApi.getLLMModels, settingsApi.getScenes, settingsApi.getWorkspacePrediction, settingsApi.listLLM, settingsApi.listMcpTokens, settingsApi.updateLLM, settingsApi.updateScenes, settingsApi.updateWorkspacePrediction, settingsApi.validateLLM, workspacesApi.list
- 状态：已完成静态索引，下一步逐页核对领域对象、后端路由和数据库实体。

## 审计项 4：内容工坊与创作子页

- 业务目标：内容工坊管理真实 creation，完成发布前确认后进入审核队列；文章、脚本、选题、图片工作室复用真实商品/知识/策略上下文生成并保存历史。
- 领域模型：Creation、Offer、TopicPlan、ImageGenerationJob、ReviewBatch/ReviewList、PublishingJob；视频生成页面明确排除当前范围。
- 接口契约：工坊主页面使用 creations/offers/publish/review/KOL API；工作室组件使用 offers、strategy、apps、image-generation 等 API；页面壳通过 `_components/studio-real-pages.tsx` 下沉请求。
- 前端展示：`/content` 展示创作列表、发布前确认、审核队列；`article/script/image/topic` 为工作室壳，真实逻辑位于共享组件；`videos` 只展示范围说明。
- 实际实现：主链请求均通过 `contentApi` 封装；工作室存在流式生成、历史查询、失败状态与素材入库分支。未发现页面级 mock 成功 fallback。`videos` 页面是明确禁用能力的可达说明页。
- 影响：页面与组件物理分离，单看路由页会误判为无功能；需要沿组件树审计。视频页可达但不提供生成能力，属于明确范围策略，不是死代码。
- 状态：静态映射完成；待真实浏览器截图验证主链可达性与状态文案。

## 审计项 5：品牌、商品、知识库、KOL

- 业务目标：商品是内容生产主对象；品牌资料、知识、素材、创作方向和 KOL 关系按 Workspace/Offer 范围组织并供创作链引用。
- 领域模型：BrandKit、Offer、KnowledgeItem、Asset、StrategyUnit、KOLProfile、WorkspaceKOLRelation。
- 接口契约：前端 API 模块分别对应 `/brandkits`、`/offers`、`/knowledge`、`/ai/kol-profiles` 与 `/ai/workspace-kol-relations`；统一使用分页归一化与 `contentApi`。
- 前端展示：品牌页维护颜色、字体、品牌语气、Logo 与异步语气建议；商品页支持商品+知识原子创建、删除和完整度；商品详情拆分素材、知识、策略、品牌、记忆；知识库支持手工/批量/文件/URL/AI 推断；KOL 页区分档案与 Workspace 合作关系。
- 实际实现：已发现真实 CRUD、异步任务轮询、范围参数和错误态；未发现页面级成功 fallback。品牌页存在 workspace bundle 与 offer kit 两种读取入口，需继续核对是否形成重复事实源。商品创建同时调用 AI 推断与 `/with-knowledge` 原子接口，需核对失败回滚与重复命令语义。
- 影响：同一品牌资料可能由 workspace bundle、单 kit 列表和 offer kit 多入口读取；若更新路径不一致会产生展示漂移。AI 推断失败路径需确认不会残留半成品。
- 状态：静态映射完成；待后端服务实现与浏览器交互验证。

### 审计方法纠偏与品牌裁决（用户确认）

- 此前仅凭摘要/选择性检索形成的设置、内容工坊、品牌/商品/知识/KOL结论，统一降级为“静态初查，未闭环”，不得视为已核验事实。
- 后续每项必须具备：逐文件代码阅读、后端实现核对、前端可见行为核对、浏览器点击或明确环境阻断证据，再写入结论。
- 品牌事实源裁决：允许两级继承。Workspace BrandKit 作为默认事实，Offer BrandKit 作为明确覆盖；页面需表达继承关系，接口与数据层需验证覆盖优先级。

### 品牌继承字段裁决（用户确认）

- Offer BrandKit 仅对 `brand_voice` 继承 Workspace BrandKit 默认值。
- colors、fonts、asset links 不做后端字段继承；任何 UI 复用必须显式标注来源，不得伪装为 Offer 自有配置。

### 审计项 5 代码核验补充

- BrandKitService.create 对 Workspace scope 强制单例；Offer scope 允许独立 kit。
- BrandKitService.get_merged 仅在 Offer kit 的 `brand_voice` 为空时从 Workspace kit 注入；该操作直接修改 ORM 对象内存字段但未提交，属于响应投影，不改变数据库事实。
- 颜色、字体、asset link 服务均按 kit_id 独立 CRUD，无继承查询。
- `/brandkits/for-workspace/{workspace_id}` 返回 workspace_kit、offer_kits、offers 映射；这是聚合读取入口，不是第二数据表。
- OfferService.create_with_knowledge 使用 `command_id` 作为 Offer 主键，并在 PostgreSQL 事务中加 advisory lock；重复请求比较 canonical offer/knowledge，冲突时拒绝，成功时返回 duplicate=true。
- 路由未在 `create_offer_with_knowledge` 显式 commit，事务提交边界依赖请求生命周期/中间件；需继续核对数据库 session teardown 是否自动提交，否则可能出现“接口返回成功但未持久化”的事实风险。
- 数据库 session `get_db` 在成功 yield 后统一 commit，因此 create_with_knowledge 路由虽未显式 commit，仍会在请求成功结束时持久化；异常统一 rollback。该项风险排除。

## 审计项 6：策略仿真、发布中心、报告

- 业务目标：策略仿真对真实 creation 做 Oransim 评审并结合平台指标学习排序；发布中心以草稿优先提交外部执行；报告对预测与实际指标做 Workspace/日期/平台聚合。
- 领域模型：StrategySimulation、Creation、Offer、PublishingJob、PlatformAccount、TaskRun、Usage/metrics catalog、Prediction snapshot。
- 接口契约：策略页调用 offers/creations、strategy-simulations；发布页调用 publishing-executors、publish、platform-accounts、assets；报告页调用 reports 与 metrics catalog。
- 前端展示：策略页有评审状态轮询、原始/校准分、样本阈值和平台权重；发布页展示能力、账号、草稿任务、候选确认和指标；报告页展示 prediction-vs-actual。
- 实际实现：发布执行器 `sync-metrics`、`confirm-draft`、`restart-poll`、`confirm-public-candidate` 路由统一调用 `_automation_disabled()`，实际返回禁用错误；但前端 API 暴露并调用相应操作，需确认这些按钮是否在能力状态为 false 时完全隐藏/禁用。
- 影响：若前端仍展示可点击确认/同步动作，则属于注册/展示与后端实际能力错位；若仅保留 draft submit 且明确 draft_only_product，则为受控禁用能力。
- 报告接口要求 `workspace_id/start_date/end_date`，前端需核对日期区间是否始终传递且没有默认“当前企业”伪信息。
- 状态：策略静态映射完成；发布禁用动作存在事实冲突，待业务确认与页面条件核验；报告待逐字段核验。

### 发布执行器禁用动作裁决（用户确认）

- metrics 同步、草稿确认、轮询重启、公开候选确认当前后端统一禁用。
- 前端保留入口用于表达能力边界，但必须禁用控件并显示“当前未启用”；不得发送请求后再以错误代替状态。

### 发布执行器禁用动作裁决（用户确认）

- metrics 同步、草稿确认、轮询重启、公开候选确认当前后端统一禁用。
- 前端保留入口用于表达能力边界，但必须禁用控件并显示“当前未启用”；不得发送请求后再以错误代替状态。

## 审计项 7：DAM 页面与真实后端边界

- 业务目标：DAM 页面应管理真实媒体、脚本与成片，并通过 DAM 服务完成上传、关联、审核与删除。
- 领域模型：前端 `MediaFile`、`ScriptItem`、`VideoItem`；后端真实 DAM 服务能力需以 `frontend/src/lib/api/dam.ts` 与 `apps/api/dam` 骨架为准。
- 接口契约：DAM 页面读取 `damService.getMediaList/getPublishedScripts/getVideoList`，但页面内另有本地 `folders`、`files`、`scripts`、`videos` 状态与创建/删除 toast。
- 前端展示：DAM 首页、脚本、成片页展示上传、删除、创建、审核、关联等可操作控件。
- 实际实现：`availableScripts` 在多个页面硬编码为空数组；脚本页创建/删除动作更新本地状态并显示成功 toast；成片页上传/删除同样存在本地状态路径；DAM 后端当前为骨架，不能证明这些操作已持久化。
- 影响：存在真实读取 + 本地伪写入混合，用户可能看到“创建成功/上传成功/已删除”但刷新后消失，属于伪功能与注册/展示不一致候选问题。
- 状态：事实已确认，业务边界待裁决。

## 审计项 7：DAM 页面与真实后端边界

- 业务目标：DAM 页面应管理真实媒体、脚本与成片，并通过 DAM 服务完成上传、关联、审核与删除。
- 领域模型：前端 MediaFile、ScriptItem、VideoItem；后端真实 DAM 服务能力需以 dam.ts 与 apps/api/dam 为准。
- 接口契约：DAM 页面读取 getMediaList/getPublishedScripts/getVideoList，但页面内另有本地 folders、files、scripts、videos 状态与创建/删除 toast。
- 前端展示：DAM 首页、脚本、成片页展示上传、删除、创建、审核、关联等控件。
- 实际实现：availableScripts 在多个页面硬编码为空数组；脚本页创建/删除动作更新本地状态并显示成功 toast；成片页上传/删除同样存在本地状态路径；DAM 后端当前为骨架，不能证明这些操作已持久化。
- 影响：存在真实读取 + 本地伪写入混合，用户可能看到成功但刷新后消失，属于伪功能与注册/展示不一致候选问题。
- 状态：事实已确认，业务边界待裁决。

## 审计项 7：DAM 页面与真实后端边界

- 业务目标：DAM 页面应管理真实媒体、脚本与成片，并通过 DAM 服务完成上传、关联、审核与删除。
- 领域模型：前端 MediaFile、ScriptItem、VideoItem；后端真实 DAM 服务能力需以 dam.ts 与 apps/api/dam 为准。
- 接口契约：DAM 页面读取 getMediaList/getPublishedScripts/getVideoList，但页面内另有本地 folders、files、scripts、videos 状态与创建/删除 toast。
- 前端展示：DAM 首页、脚本、成片页展示上传、删除、创建、审核、关联等控件。
- 实际实现：availableScripts 在多个页面硬编码为空数组；脚本页创建/删除动作更新本地状态并显示成功 toast；成片页上传/删除同样存在本地状态路径；DAM 后端当前为骨架，不能证明这些操作已持久化。
- 影响：存在真实读取 + 本地伪写入混合，用户可能看到成功但刷新后消失，属于伪功能与注册/展示不一致候选问题。
- 状态：事实已确认，业务边界待裁决。
