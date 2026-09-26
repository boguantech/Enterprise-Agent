## ADDED Requirements

### Requirement: Media preview controls reach a real capability or are not clickable

素材与成片列表中的预览控件 SHALL 到达真实能力，SHALL NOT 以可点击控件承载硬编码的"不可用"文案。

DAM 列表接口已返回可用的短期访问 URL；前端 SHALL 接线该 URL 做浏览器原生预览。未实现的能力（如视频抽帧缩略图）SHALL NOT 通过一个恒不可用的控件暴露给用户。

#### Scenario: 真实预览可用

- **WHEN** 用户在素材或成片列表点击预览控件
- **THEN** 系统 SHALL 使用后端返回的短期访问 URL 呈现可播放的预览，SHALL NOT 显示"不可用"占位文案

#### Scenario: 预览 URL 缺失时给出稳定业务原因

- **WHEN** 某对象没有可用的访问 URL
- **THEN** 控件 SHALL 呈现为不可用并给出稳定的业务原因，SHALL NOT 静默失败或显示技术错误

#### Scenario: 未实现的抽帧能力不再以控件呈现

- **WHEN** 视频抽帧缩略图能力未实现
- **THEN** 系统 SHALL NOT 提供一个点击后只弹出"抽帧不可用"固定文案的控件

### Requirement: Download actions resolve the resource type through one shared decision

素材与成片分布在多个页面，同一业务对象的下载 SHALL 通过唯一的共享判定入口决定使用素材端点还是成片端点。单对象下载、批量下载与三个页面的下载动作 SHALL 全部复用该判定。

#### Scenario: 同一对象跨页端点一致

- **WHEN** 同一对象分别从 `/dam`、`/dam/videos`、`/dam/audits` 下载
- **THEN** 三处 SHALL 得到同一端点与同一结果

#### Scenario: 批量下载复用同一判定

- **WHEN** 用户批量下载多个对象
- **THEN** 每个对象 SHALL 经同一共享判定入口解析其端点后逐个下载

### Requirement: Dead product affordances are removed rather than left unreachable

登录页与设置页 SHALL NOT 保留无处理逻辑的死链或语义不实的设置项。

#### Scenario: 不可达入口被移除

- **WHEN** 一个入口指向 `href="#"` 且点击后无任何状态变化与请求
- **THEN** 该入口 SHALL 从产品面移除

#### Scenario: 本机范围的偏好如实标注

- **WHEN** 一项偏好仅存储于浏览器本地而无服务端持久化
- **THEN** UI SHALL 明确标注其为本机偏好，SHALL NOT 以账号设置的语义呈现

### Requirement: Single-object read endpoints reach a product surface

已交付但无调用方的单对象只读端点 SHALL 逐条收敛为三种结局之一，且不留第四种含糊状态：接线到对应详情面、记录 owner 与保留意图、或移除。仅"路由存在且返回业务 404"不构成收敛依据——后端存在不构成产品能力。

本项覆盖三条端点：`GET /api/v1/platform-accounts/{id}`、`GET /api/v1/dam-proxy/upload-tasks/{id}`、`GET /api/v1/dam-proxy/media/{id}`。

#### Scenario: 单对象读取由详情面驱动

- **WHEN** 用户在平台账号详情、上传任务续传或 DAM 素材抽屉中查看单个对象
- **THEN** 前端 SHALL 调用该对象的单对象读取端点，SHALL NOT 以整表列表重载代替单对象读取

#### Scenario: 收敛结论逐条可查

- **WHEN** 审计任一上述端点
- **THEN** 该端点在验收矩阵中的行 SHALL 记录其结局（接线 / 保留+owner / 移除）与判定依据；标记为"接线"的端点 SHALL 有真实前端调用方

### Requirement: 生成物在浏览器入口可达

应用以相对路径下发的生成物（`/uploads/...`）SHALL 在浏览器验收入口可达。SHALL NOT 出现"同一地址在 API 直连返回 200、在浏览器入口返回 404"的分叉。

后端下发形状 SHALL NOT 因本项而改变 —— 修的是入口的转发缺失，不是地址的表示方式。

#### Scenario: 生成物在入口可达

- **WHEN** 一个生成物（图片、封面或合成视频）以相对路径下发
- **THEN** 该地址经浏览器入口 SHALL 返回成功状态，使前端预览元素可加载

#### Scenario: 入口与直连一致

- **WHEN** 同一生成物地址同时经浏览器入口与 API 直连请求
- **THEN** 两者的状态 SHALL 一致；不一致即入口转发缺失

### Requirement: 长耗时同步请求不被入口提前切断

浏览器入口 SHALL NOT 以短于业务最长耗时的超时切断请求。当产品保留同步长请求语义时，入口超时 SHALL 覆盖该语义的实际耗时上限。

#### Scenario: 长耗时请求经入口完成

- **WHEN** 一个业务请求的正常耗时长于入口默认超时
- **THEN** 该请求经入口 SHALL 正常完成并返回业务状态，SHALL NOT 返回代理层错误

#### Scenario: 同步语义的代价被记录

- **WHEN** 产品选择以同步长请求而非异步任务承载一个长耗时操作
- **THEN** 该取舍与根治手段 SHALL 在变更设计文档中登记，使"止血"与"根治"不被混为一谈
