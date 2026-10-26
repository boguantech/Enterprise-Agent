# Context and approved scope

执行已裁决本地工单，业务决定见temp/data/issues/2026-10-26/review/decisions.md。当前是apply阶段；未配置Linear绑定，hook不操作外部工单。基线bbfba49，分支fix/issues-20261026。部署与生产存量apply未批准。

# Defect classes and invariants

1. 命令身份未区分可复用实体的轮次；命令必须指向观察到的当前版本，同轮重试只回放一次。
2. 展示投影丢失已有业务事实；字段只能展示其真实含义，不按表格位置或其他字段代替。
3. 重试丢失任务身份；同次上传保持单一任务事实，网络异常不等于重新创建。
4. 上传边界与错误类别混淆；业务文件预算和传输请求预算分别明确，错误按真实HTTP/任务事实处理。
5. 预览引用指向原图或为空；真实缩图由现有生成边界产出，历史修复范围可预览且按Workspace限制。
6. 文本语义与处理阶段不符；渲染复用现有安全组件；助手仅规范新的模型输出，不修改历史或解析语法。
7. 局部任务写入全局布尔值；异步状态归属于实际操作对象。

# Implementation boundaries

复用ReviewTask.task_version和RequestReceipt，不新增轮次表；版本由页面读取后随审核命令传递，Content签名后DAM校验。回放早于状态校验，同轮重复不再写版本/outbox。现有本地编辑复用Task规则不变。

业务人员投影在DAM既有当前Workspace资源边界读取本地用户display_name；Content来源复用已有签名身份/提交来源，不跨schema外键、不暴露email/存储key/技术快照。关联脚本复用已有来源字段。不存在的信息显示未返回，不能捏造。

成片复用当前任务上传事实和现有请求层，按钮同步锁配合UI进度；单次上传保存policy/task/key和对象写入状态，失败先读任务。单文件500MiB与请求520MiB明确区分；网关改动仅写部署候选配置，未经批准不改线上。缩图外部I/O使用临时文件/流，避免500MiB重复驻留内存；复用已有Pillow/ffmpeg和S3 adapter。

缩略图工具限定Workspace、默认dry-run、输出精确ID/原因和计数；apply只补缺失或原图充预览，不改原图和业务内容。Content资产按原存储治理，DAM按现有对象适配器治理，无全库自动清洗。

预览接口删除历史原图兜底：缺少派生图明确不可用，由限定清单补齐；本地preview_availability仅available/unavailable。DAM软引用不在Content保存预览，前端通过现有source_domain判定远端读取，缩略图合同按service audience签名，文件读取/解析仍走original。删除生图持久化中原有普通文件hash计算及已无消费者的image_bytes参数；四个生产调用同步替换。

# Minimal design gate

结构性：以轮次、实体ID、任务和预览事实修复共同根因。负担：用户不新增必填配置，现有脚本必填规则只纠正文案。可确定性：版本、身份、字节、失败类型由系统读取。复杂度：无新依赖/表/服务/调度框架；只扩展当前DTO和调用。泛用性：不绑定具体脚本、文件名或模型回答；历史记录按显式范围而非特例修补。

# Verification and rollout

真实400/500MiB输入暴露确认响应超时：对象及ready事实已提交，缩图后处理使15s浏览器请求失去响应。最小修复复用现有任务读取：仅对Axios网络/超时错误，在同次调用内读原task；ready才完成，pending保持原错误可重试，明确HTTP拒绝直接抛出。这样复用同一事实边界，不新增后台队列、服务或延长全局超时。回滚仅共享前端helper；验收确认响应丢失后create/store各一次、GET ready、403拒绝不被改判成功。

先为审核重提与幂等、上传恢复/大小边界和真实缩图写能触发生产边界的回归。类型检查、对应后端/前端行为测试与严格Spec校验完成后，审阅全部diff并记录净行数。候选部署、健康切换、当前Workspace存量apply、EgoLite点击与前后图报告均等待用户明确部署批准。保留旧容器，无自动合并。
