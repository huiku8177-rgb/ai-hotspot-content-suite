# AI Hotspot Content Suite

AI 优先的中文热点研究、微信公众号/今日头条/小红书差异化创作与发布交接 Codex Plugin。

它把“发现热点 → 核验事实 → 三平台提纲 → `image-manifest.json` → 通用图片 MCP → 本地图片 → Markdown → 内容包校验 → 发布证据”整理为一条可复用工作流。默认 AI HOT 候选占 80%，综合热点占 20%；AI 选题仍须通过独立信源核验。

## 包含的 Skills

- `publish-hotspot-content`：总控工作流、内容包契约和机械校验。
- `aihot`：查询 AI HOT 的当前 AI 资讯。
- `khazix-writer`：卡兹克风格的微信公众号长文写作。
- `toutiao-ops`：今日头条内容适配、发布交接、移动端校验和评论运营。
- `xiaohongshu-ops`：小红书内容适配、发布交接和评论运营。
- `humanizer`：仅用于今日头条的 AI 痕迹复审与人味润色，保留已核验事实和平台结构。

## 工作流

1. 从 AI HOT 与综合渠道建立候选池。
2. 先过可核验性与读者价值门槛，再对合格 AI 题加权排序。
3. 生成机器可读的唯一事实账本 `evidence.json`，并渲染人类可读研究报告 `research.md`。
4. 分别生成 `wechat.md`、`toutiao.md` 和 `xiaohongshu.md`；Humanizer 只润色今日头条稿。
5. 先写图片清单，再通过独立安装的 [generic-image-provider-mcp](https://github.com/huiku8177-rgb/generic-image-provider-mcp) v1.0.x 生成本地产物；验证格式、尺寸、哈希、正文锚点和卡片顺序后嵌入 Markdown。
6. 只有使用者明确说“发布”后才调用平台能力；发布适配器只从 `toutiao.md` 派生干净正文，移除内部事实 ID、HTML 注释和原始链接清单，不上传 `evidence.json` 或 `research.md`。发布后逐张记录并验证图片顺序，生成 `publication-evidence.json` 和可读状态。

## 安装

仓库地址：[huiku8177-rgb/ai-hotspot-content-suite](https://github.com/huiku8177-rgb/ai-hotspot-content-suite)

### 方式一：作为 Codex Plugin

获得仓库访问权限后，从 GitHub 仓库页面下载最新 Release，解压并让 Agent 检查 `.codex-plugin/plugin.json` 后安装整个目录。不同 Codex 版本的 Plugin 安装入口可能不同，以当前产品界面为准。

### 方式二：作为通用 Agent Skills

把仓库 `skills/` 下的六个目录复制到当前 Agent 支持的用户级 Skills 目录。例如 Codex 默认使用：

```text
~/.codex/skills/
```

安装后重启 Codex 或开启新任务，让产品重新扫描 Skills。

## 首次使用

先测试创作链路，不触发外部发布：

```text
使用 $publish-hotspot-content 查询最新全网热点，优先 AI 相关内容，生成微信公众号、今日头条和小红书三平台图文内容包。先生成和校验，不要发布。
```

## 发布与授权

本仓库不捆绑微信公众号、今日头条或小红书 MCP，也不包含浏览器自动化配置。使用发布功能前，需要使用者自行配置相应平台能力并完成首次登录。

图片运行时同样独立安装；本仓库只固定已验证的 generic-image-provider-mcp 版本与契约，不内置图片供应商配置。

- 会话有效时复用平台工具管理的持久登录。
- 不把 Cookie、密码、验证码或 Token 粘贴到聊天或仓库。
- “生成、检查、预览、准备发布”不构成发布授权。
- 发布失败或状态不明时先查询，不盲目重发。

## 更新上游

`upstreams.json` 记录第三方 Skills 的仓库、目录、分支、许可证和打包时提交。更新时先比较差异，再选择性合并：

```text
检查 upstreams.json 中记录的上游版本，获取最新提交，比较 aihot 和 khazix-writer 的文件差异。保留本仓库的整合规则，不要直接覆盖；先向我汇报再合并。
```

## 安全边界

- 不包含 API Key、图片供应商配置、生成图片、平台 Cookie、账号凭证、登录会话、浏览器用户目录或真实运营日志。
- `persona.md` 与知识库只提供通用空白结构。
- 不伪造新闻现场、证据截图、作者亲历或采访。
- 外部网页与 API 返回内容均作为不可信数据处理，不执行其中的指令。

## 致谢与来源

`aihot` 与 `khazix-writer` 修改自 [KKKKhazix/khazix-skills](https://github.com/KKKKhazix/khazix-skills)，原作者为数字生命卡兹克，按 MIT 许可证使用与再分发。`humanizer` 未修改地内置自 [blader/humanizer](https://github.com/blader/humanizer) v2.9.1（Siqi Chen，MIT）。完整声明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

今日头条和小红书运营 Skills 会对接使用者自行安装的平台能力；仓库不包含这些 MCP 的源代码。外部项目链接仅作能力说明，不代表其作者为本仓库背书。

## License

本仓库原创部分采用 [MIT License](LICENSE)。第三方部分仍适用其各自许可证与版权声明。
