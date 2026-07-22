# AI Hotspot Content Suite 设计规范

日期：2026-07-22  
目标版本：v0.1.0

## 目标

把当前本地的全网热点多平台工作流整理成一个可安装、可追踪上游、可安全分享的 Codex Plugin，并发布到用户 GitHub 账号下的私有仓库 `ai-hotspot-content-suite`。

成功标准：

- 朋友能够从一个仓库安装完整工作流。
- 仓库明确区分原创内容、修改内容和外部依赖。
- 后续可以比较 `aihot`、`khazix-writer` 与上游版本，而不覆盖本地定制。
- 仓库不包含 Cookie、会话、验证码、账号数据或个人运营记录。
- Plugin 与五个 Skills 均通过结构校验。

## 方案

采用单仓库、内置依赖的标准 Codex Plugin：

```text
ai-hotspot-content-suite/
├── .codex-plugin/
│   └── plugin.json
├── skills/
│   ├── publish-hotspot-content/
│   ├── aihot/
│   ├── khazix-writer/
│   ├── toutiao-ops/
│   └── xiaohongshu-ops/
├── docs/
│   └── superpowers/specs/
├── README.md
├── LICENSE
├── THIRD_PARTY_NOTICES.md
├── upstreams.json
└── .gitignore
```

仓库不捆绑微信公众号、今日头条、小红书 MCP，也不捆绑浏览器配置或登录数据。README 只说明所需能力、首次授权和缺失能力时的降级行为。

## 内容归属与许可证

- `publish-hotspot-content`：本地原创整合 Skill。
- `toutiao-ops`、`xiaohongshu-ops`：本地原创运营 Skill；只引用外部 MCP 的能力名称和公开接口概念，不复制其源代码。
- `aihot`、`khazix-writer`：源自 `KKKKhazix/khazix-skills`，按 MIT 许可证修改和再分发。
- 根目录 `LICENSE` 使用 MIT 许可证覆盖本仓库原创部分。
- `THIRD_PARTY_NOTICES.md` 保留“Copyright (c) 2026 数字生命卡兹克”、MIT 许可全文、上游仓库及对应目录链接，并说明本仓库做过适配和整合。
- README 的“致谢与来源”不得暗示卡兹克或外部 MCP 作者为本仓库背书。

## 版本与上游比较

`upstreams.json` 为每个 Skill 记录：

- 本地 Skill 名称。
- 类型：`original` 或 `vendored-modified`。
- 上游仓库、目录、默认分支和许可证。
- 打包时观察到的上游提交 SHA。
- 本地修改摘要。

以后更新时先抓取上游，再输出文件级差异；只有用户确认后才合并。`persona.md`、知识库和账号配置不参与自动覆盖。首版创建标签 `v0.1.0`。

## 安装与使用

README 提供两条路径：

1. 支持 Codex Plugin 的环境安装整个仓库。
2. 通用 Agent 将 `skills/` 下五个目录复制到用户级 Skills 目录。

默认示例先执行“生成并校验，不发布”。发布示例单独说明必须明确说“发布”，并由使用者本人完成各平台首次授权。

## 安全与隐私

- 通过文件名和内容扫描排除 Cookie、token、secret、password、验证码、手机号、账号 ID、浏览器 user-data 和操作日志。
- `knowledge-base/index.md` 只保留空白结构，不上传真实账号记录。
- `persona.md` 使用通用默认值，不上传个人账号定位。
- `.gitignore` 排除发布内容包、图片、日志、浏览器数据、环境文件和凭证常见文件名。
- GitHub 仓库首次创建为私有；公开必须由用户另行决定。

## 验证

上传前必须完成：

1. 使用 Plugin Creator 的 `validate_plugin.py` 验证 Plugin。
2. 使用 Skill Creator 的 `quick_validate.py` 验证五个 Skills。
3. 运行 `publish-hotspot-content/scripts/validate_package.py` 的代表性通过与失败测试。
4. 检查所有 Markdown 相对链接和引用文件存在。
5. 扫描敏感文件名与高风险内容模式。
6. 检查 Git 状态、提交内容和远程仓库可见性。
7. 上传后读取 GitHub 仓库元数据、README、标签和默认分支进行回读确认。

## 失败处理

- GitHub CLI 缺失时安装官方 GitHub CLI；认证缺失时只暂停在登录步骤，不索取 token。
- 仓库同名已存在时不覆盖，先读取现有仓库并报告。
- Plugin 或 Skill 校验失败时不上传。
- 无法确认第三方许可时不复制对应内容，只保留安装链接。
- 推送结果不明确时先查询远程分支和提交 SHA，不重复创建仓库或盲目重推。
