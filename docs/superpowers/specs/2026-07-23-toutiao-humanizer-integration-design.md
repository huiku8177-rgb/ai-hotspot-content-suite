# 今日头条 Humanizer 接入设计

日期：2026-07-23  
目标：把 `blader/humanizer` 作为今日头条专用润色层完整内置到 AI Hotspot Content Suite，同时保持事实、头条原生结构和发布契约不变。

## 范围

- 微信继续由 `khazix-writer` 完成写作与 L1–L4 活人感自检。
- 小红书继续使用现有平台写作规则。
- Humanizer 只处理 `toutiao.md`，不介入 `research.md`、微信稿或小红书稿。
- 仓库内置 Humanizer，安装整套 Plugin 时不要求使用者另行安装依赖。

## 工作流

1. 根据 `research.md` 和头条写作规则生成头条原生初稿。
2. 在润色前提取并锁定事实、数字、日期、人物、引语、链接、图片引用、HTML 注释、一级标题和二级标题数量。
3. 以 Embedded 模式运行 Humanizer 的完整“初稿改写 → AI 痕迹复审 → 事实增量复审 → 最终改写”循环，只接收最终正文。
4. 将润色稿与 `research.md`、润色前快照进行核对。发现新事实、新经历、新数据、新引语或新来源时，拒绝该稿并重新润色。
5. 重新检查头条契约。确保正文仍有 4–6 个二级标题、1800–4500 个可见字符、原有链接与元数据未丢失。
6. 通过文字验收后生成并嵌入图片，再运行现有内容包验证器。
7. 只有用户明确授权发布后，才把最终 `toutiao.md` 交给 `toutiao-ops`。

## 规则优先级

发生冲突时按以下顺序裁决：

1. `research.md` 中已核验的事实及不确定性边界。
2. 今日头条的平台契约、文章结构和原生话题要求。
3. 用户提供的账号语气或写作样本。
4. Humanizer 的通用风格启发式规则。

Humanizer 的 33 类模式全部参与检测，但不得机械删除头条所需的小标题、信息型列表、必要短句或原生话题。单一特征不构成失败；只有成组出现、确实造成机械感时才改写。

## 文件变更

- 新增 `skills/humanizer/SKILL.md`，保留上游 MIT 许可证与版本元数据。
- 修改 `skills/publish-hotspot-content/SKILL.md`，在头条初稿和图片阶段之间加入必需的人味润色与复检。
- 新增 `skills/publish-hotspot-content/references/toutiao-humanization.md`，定义输入快照、Embedded 调用、优先级和失败处理。
- 更新 `skills/publish-hotspot-content/references/toutiao-writing.md` 与输出契约，声明润色后仍需满足头条结构。
- 增加针对 Humanizer 路由、事实锁和结构保持的测试。
- 更新 Plugin 元数据、README、`upstreams.json` 与 `THIRD_PARTY_NOTICES.md`，将 Humanizer 作为 MIT 许可的内置上游依赖记录。
- 将验证后的仓库版 Skill 同步到用户级本地 Skills 目录。

## 失败处理

- Humanizer 不可用：创作停止在未润色草稿，不得标记为可发布。
- 事实增量检查失败：丢弃润色稿，基于原始头条初稿重跑，不在错误稿上继续修补。
- 标题、链接、HTML 注释或平台结构损坏：恢复锁定内容后重跑结构验证。
- 篇幅越界：在不删除关键事实的前提下调整；仍无法满足时输出失败原因，不发布。
- 发布状态不明：沿用现有流程先查询，禁止盲目重发。

## 测试与验收

1. RED：证明当前工作流没有 Humanizer 路由、事实锁和对应上游声明。
2. GREEN：结构测试确认头条初稿之后必经 Humanizer，微信和小红书不触发它。
3. 使用含套话、机械排比、模糊归因和连续短句的头条样稿做润色场景测试。
4. 使用带数字、日期、引语、链接、HTML 注释和 4–6 个二级标题的样稿，确认润色后这些不变量仍保留。
5. 确认新增事实会触发失败，结构合规稿通过现有 `validate_package.py`。
6. 运行 Skill、Plugin、Markdown 链接、许可证、敏感信息和 Git 状态检查。
7. 提交并推送后，从 GitHub 回读默认分支文件和提交 SHA。

## 来源与许可证

Humanizer 来源：[blader/humanizer](https://github.com/blader/humanizer)。接入时锁定实际使用的上游提交与版本，保留 Siqi Chen 的版权声明和完整 MIT 许可证。本仓库对其调用边界、中文平台优先级和验证流程所做的修改会在第三方声明中列明。
