# 输出契约

```text
outputs/YYYY-MM-DD-<topic-slug>/
├── evidence.json
├── research.md
├── image-manifest.json
├── wechat.md
├── toutiao.md
├── xiaohongshu.md
├── publish-status.md
├── publication-evidence.json
└── images/
    ├── wechat/
    ├── toutiao/
    └── xiaohongshu/
```

### Evidence traceability

- 先创建并验证规范 `evidence.json`，再从该账本渲染 `research.md`；后者必须与确定性渲染结果一致。
- Every `toutiao.md` H2 section contains exactly one `<!-- evidence: F001,F003,Q002 -->` comment using known fact or quote IDs.
- Keep evidence comments in the delivered content package for audit, and remove them from platform text when publishing.

要求：

- `evidence.json` 是规范、机器可读的事实账本；`research.md` 只是从该账本渲染的人类可读报告。
- `image-manifest.json` 是图片计划、产物元数据、嵌入位置和生命周期的唯一机器契约。
- 三份稿件都包含一个最终一级标题、可直接发布的正文和正文图片相对路径。
- 标题候选和发布备注可放在文首 HTML 注释中；发布适配器必须排除该注释。封面路径只记录在 `image-manifest.json`，不在稿件中重复维护。
- `toutiao.md` 包含 4—6 个二级标题和 3—5 个正文图片引用，封面不计入。
- `xiaohongshu.md` 还要包含标题候选、标签、图片卡顺序和逐卡文案。
- 创作模式的 `publish-status.md` 标记所有平台为 `not_requested`。
- `publication-evidence.json` 记录机器可验证的发布结果；`publish-status.md` 必须由它派生，不得手写成已完成。
- 发布模式记录平台、目标账号别名、标题、状态、内容 ID、公开 URL、时间、逐张图片顺序、验证结果和错误；不记录凭证。
- 所有未替换的占位符都视为校验失败。

交付或发布前运行 `scripts/validate_package.py`。硬失败必须修复；篇幅比等警告需要人工确认。

v0.3.0 仍允许读取历史内容包，但没有 `image-manifest.json` 的历史包不能自动发布；必须先迁移并通过当前校验。
