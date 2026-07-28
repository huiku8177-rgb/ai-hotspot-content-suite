---
name: xiaohongshu-ops
description: Operate a Xiaohongshu account across research, content adaptation, publishing, analytics, comment inspection, user-approved replies, and reusable account knowledge. Use for 小红书发布、账号分析、选题、检查评论、回复评论、复盘、爆款结构分析，or when another skill hands off xiaohongshu.md and images. Reuse the persisted MCP session; checking comments never authorizes replies.
---

# 小红书运营

使用持久会话的小红书 MCP 执行平台动作，并用账号人设和本地知识库保持长期一致。

## 每次开始

1. 读取 [账号人设](persona.md) 和 [知识库索引](knowledge-base/index.md)。
2. 根据任务读取对应引用：内容适配用 [写作](references/writing.md)，发布用 [发布](references/publishing.md)，评论用 [评论 SOP](references/comment-ops.md)，故障与授权用 [运行规则](references/runtime-rules.md)，复盘用 [知识库规则](references/knowledge-base.md)。
3. 先调用可用的小红书 MCP 登录状态工具。会话有效则直接复用；失效时才启动一次扫码或短信验证流程。
4. Skill 不读取、显示、复制或手工保存 Cookie；会话数据由 MCP 管理。

## 任务路由

### 研究、选题和写作

- 搜索同主题高互动笔记，记录标题钩子、角度、结构、评论信号、互动问题和标签组。
- 只学习可复用模式，不逐句改写，也不下载复用未授权素材。
- 按 [写作规则](references/writing.md) 输出或修订 `xiaohongshu.md` 和图片卡文案。

### 发布

- 只有用户明确说“发布、发出去、提交到小红书”才允许调用发布工具。
- 只接收已验证的稿件和 `image-manifest.json` 中属于小红书的有序图片项；封面项只进入封面槽位，card 项严格保持图片顺序，不在发布阶段擅自重写。
- 按 [发布流程](references/publishing.md) 校验并提交；把逐张实际序号和验证状态写入 `publication-evidence.json` 后再记录笔记 ID 和完成状态。
- 结果不明确时先查询自己的笔记或草稿，禁止盲目重复发布。

### 检查评论

- “检查评论、看看最新评论”只读取和汇总，绝不发送回复。
- 优先使用通知或评论查询工具；输出新评论数量、最新 3—5 条摘要和风险信号。
- 记录评论 ID，排除已经处理的评论。

### 回复评论

- 只有用户明确说“回复、逐个回复、批量回复”才执行。
- 严格遵循 [评论 SOP](references/comment-ops.md)：先对位、再输入、后发送；默认每轮只发一条。
- 高风险评论只展示并等待用户决定，不自动发送。
- 不自动点赞、收藏、关注、私信、删除评论，也不到他人笔记下主动批量互动。

### 数据复盘

- 查询自己的笔记表现和操作日志，区分曝光、点击、互动与评论质量。
- 按 [知识库规则](references/knowledge-base.md) 沉淀证据、判断、动作和结果，不记录任何凭证。

## MCP 映射

优先使用具有以下能力的持久会话 MCP；工具名允许版本差异：

- 登录：`xhs_check_auth_status`、`xhs_add_account`、`xhs_check_login_session`、必要时 `xhs_submit_verification`。
- 搜索与详情：`xhs_search`、`xhs_get_note`、`xhs_user_profile`。
- 自有内容：`xhs_get_my_notes`、`xhs_get_notifications`。
- 发布：`xhs_publish_content`、`xhs_publish_video` 或草稿工具。
- 回复：`xhs_reply_comment`。
- 统计与记录：`xhs_get_account_stats`、`xhs_get_operation_logs`。

找不到对应 MCP 时说明缺少哪项能力并停止外部动作；可以继续生成稿件、回复草稿或待执行清单，但不得假装已经发布或回复。

## 安全边界

- 不因“检查、预览、准备”执行发布或回复。
- 不绕过验证码、平台风控、权限检查或账号限制。
- 不虚构个人经历、商业承诺、联系方式或后台数据。
- 同一操作只重试一次；状态不明先查询，避免双发。
- 参考外部小红书运营项目的流程结构，不复制无明确许可证的代码或文本。
- 不把 Cookie、Authorization、Token、API Key、私有上传 URL 或其他密钥写入 `publication-evidence.json`。

