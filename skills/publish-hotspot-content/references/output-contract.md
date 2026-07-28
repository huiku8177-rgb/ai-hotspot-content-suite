# 输出契约

```text
outputs/YYYY-MM-DD-<topic-slug>/
├── research.md
├── wechat.md
├── toutiao.md
├── xiaohongshu.md
├── publish-status.md
└── images/
    ├── wechat-cover.png
    ├── wechat-body-01.png ...
    ├── toutiao-cover.png
    ├── toutiao-body-01.png ...
    ├── xhs-01-cover.png
    └── xhs-02.png ...
```

要求：

- `research.md` 是唯一事实底稿。
- 三份稿件都包含一个最终一级标题、可直接发布的正文和正文图片相对路径。
- 标题候选、封面路径和发布备注放在文首 HTML 注释中；发布适配器必须排除该注释。
- `toutiao.md` 的注释区必须包含 `话题策略版本：dynamic-5-v1`，并记录恰好 5 行 `原生话题：名称|平台ID|平台热度依据`。
- `toutiao.md` 包含 4—6 个二级标题和 3—5 个正文图片引用，封面不计入。
- `xiaohongshu.md` 还要包含标题候选、标签、图片卡顺序和逐卡文案。
- 创作模式的 `publish-status.md` 标记所有平台为 `not_requested`。
- 发布模式记录平台、目标账号别名、标题、状态、内容 ID、公开 URL、时间、验证结果和错误；不记录凭证。
- 所有未替换的占位符都视为校验失败。

交付或发布前运行 `scripts/validate_package.py`。硬失败必须修复；篇幅比等警告需要人工确认。
