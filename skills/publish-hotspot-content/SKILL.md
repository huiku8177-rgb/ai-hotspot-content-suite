---
name: publish-hotspot-content
description: Use when the user asks for 全网热点、AI 热点、热点文章、公众号/今日头条/小红书差异化稿件、图文内容包，or asks to publish a prepared multi-platform package.
---

# 全网热点多平台创作

从读者价值倒推选题、证据、表达和发布。目标不是追最多热点，而是稳定产出一篇事实可靠、AI 优先、三平台原生且可验证发布的内容。

## 第一性原则

1. **价值先于热度**：选读者能获得新事实、新解释或新行动的题，不为频率凑稿。
2. **证据先于观点**：三稿共享规范证据账本；观点力度不得超过证据。
3. **平台先于复用**：复用事实，不复用成文段落。
4. **图片参与论证**：图片解释信息或组织阅读，不作孤立装饰。
5. **发布是状态变更**：只有明确授权才提交；提交后必须查询并验证结果。

## 路由与必读文件

- “生成、整理、预览、准备发布”属于创作；“发布、发出去、提交到平台”属于发布。
- 创作时依次读取 [选题规则](references/topic-selection.md)、[研究底稿](references/research-contract.md)、三个平台写作规则、[头条人味适配](references/toutiao-humanization.md)、[图像策略](references/image-strategy.md)和[输出契约](references/output-contract.md)。
- 发布时额外读取 [平台交接](references/platform-handoff.md)。
- 不主动创建定时任务；用户单独要求后才调用产品的自动化能力。

## 创作流程

### 1. 建立 AI 优先候选池

- **REQUIRED SUB-SKILL:** 使用 `$aihot` 的精选滚动时间窗获取 AI 候选；默认最近 24 小时，不走日报，不走全量。
- **AI HOT 为默认主素材池**：标题、摘要、分类、发布时间和原始链接先从 `$aihot` 提取；综合热榜用于验证公众热度，原始页面与可信媒体用于补全和交叉核验。
- 同时联网搜集综合热榜、新闻搜索和可信媒体候选。按 [选题规则](references/topic-selection.md) 保持 AI HOT 80%、综合渠道 20%。
- 将同一事件按主体、时间和关键动作去重；检查近期内容包，避免重复选题。
- AI HOT 是发现与优先级信号，不是事实终点，也不计作独立交叉信源。

### 2. 先过门槛，再排序

- 按 [选题规则](references/topic-selection.md) 计算基础分；只有基础分合格的题才进入排序。
- 对合格 AI 题增加优先分并默认优先选择。没有合格 AI 题时才回退综合热点。
- 找到原始信源，并以至少两个独立来源核验关键数字、时间、人物和结论。
- 没有合格题时停止并说明缺口，不生成低质量稿件。

### 3. 固化规范事实账本

- 先创建并验证规范 `evidence.json`，再从该账本渲染 `research.md`；不得先手写研究报告再回填账本。
- 将事实、引用、观点、推断、网友反应和不确定项分开记录。
- 三份平台稿只能使用账本内已核验事实；新增事实必须先回填来源并重新验证、渲染。

### 4. 原生改写三平台稿

- 微信：**REQUIRED SUB-SKILL:** 使用 `$khazix-writer`，再应用 [微信写作](references/wechat-writing.md)。
- 今日头条：先抽样站内近期高传播同题材文章，再应用 [头条写作](references/toutiao-writing.md)，重新设计标题、开头、论证顺序和移动端节奏；只复用有效结构，不复制原句和独特表达。
- 小红书：应用 [小红书写作](references/xiaohongshu-writing.md)，聚焦一个核心观点，以图片卡承担结构。
- 三稿必须保持事实、数字和时间线一致，但标题、段落和论证顺序显著不同。

### 5. 今日头条人味润色与事实复检

- 仅处理结构有效、证据追踪完整的 `toutiao.md`；不得把 `evidence.json`、`research.md`、微信稿或小红书稿交给 Humanizer。
- Humanizer 永不接收或改写 `image-manifest.json` 的字段、提示词、替代文本、图片路径、锚点、序号、产物元数据或发布证据。
- **REQUIRED SUB-SKILL:** 按 [头条人味适配](references/toutiao-humanization.md) 使用 `$humanizer` 的 Embedded 模式，只接收最终今日头条 prose。
- 调用方恢复标题、二级标题、链接、证据追踪注释和其他受保护元数据，逐项对照事实账本复检后重跑内容包验证。

### 6. 生成并嵌入图片（清单驱动）

1. 三平台提纲完成后，按 [图像策略](references/image-strategy.md) 确定共享视觉主题。
2. 在 `image-manifest.json` 写全并验证所有 `planned` 项，包括平台、用途、画幅、提示词、替代文本、正文锚点或卡片序号。
3. 调用图片工具前检查通用图片 MCP 的 `provider_status.version`；本工作流已验证 v1.0.3，兼容版本限定为 v1.0.x。
4. 使用独立安装的 [generic-image-provider-mcp](https://github.com/huiku8177-rgb/generic-image-provider-mcp)，只传入允许目录内的绝对 `output_dir`。任一生成硬失败或产物不完整时停止，不进入嵌入或发布。
5. 检查本地图片格式、尺寸和字节数，把宽高、字节数和 SHA-256 写回清单，按生命周期推进状态。
6. 正文图按锚点、图片卡按序号写入 Markdown，封面只保留为平台封面槽位；Markdown 只使用内容包内相对路径。
7. 运行整包校验，确保清单、本地文件、Markdown 顺序和平台规则一致。

### 7. 验证后交付

- 按 [输出契约](references/output-contract.md) 创建内容包并替换全部占位内容。
- 运行 `python scripts/validate_package.py <内容包目录>`；存在 `FAIL` 时修复后重跑。
- `WARN` 需要人工判断并在交付说明中解释；不得跳过硬失败直接发布。
- 创作模式只将 `publish-status.md` 记为 `not_requested`。

## 发布流程

用户已明确说“发布、发出去、提交”且整包发布就绪校验通过时，按 [平台交接](references/platform-handoff.md) 执行；不要再索要重复确认。读取现有内容包，不在发布阶段擅自改稿。微信使用可用发布能力，今日头条交给 `$toutiao-ops`，小红书交给 `$xiaohongshu-ops`。今日头条作品声明默认使用“个人观点，仅供参考”，不要仅因 Agent 参与调研、写作或润色而自动选择“引用AI”；平台实时规则明确要求时按规则处理。逐平台记录内容 ID、图片顺序与验证状态；状态不明先查询，禁止盲目重发。

## 安全边界

- 不读取、显示、复制或手工保存 Cookie、AppSecret、密码和验证码；只复用工具管理的持久会话。
- 不把检查、预览、生成或评论查看解释为发布或回复授权。
- 不自动删除、覆盖或修改已发布内容。
- 不编造亲历、采访、数据、引语、现场图或证据截图。
- 不复制无明确许可证的长段文字、代码或素材。
