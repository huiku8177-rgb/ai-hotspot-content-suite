# AI Hotspot Content Suite Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Package five local Skills as a private, attributable, versioned Codex Plugin repository and publish v0.1.0 to GitHub.

**Architecture:** The repository root is the Plugin root. Five complete Skill folders live under `skills/`; repository-level metadata declares installation, provenance, licensing, security boundaries, and upstream tracking. Platform MCP servers remain external dependencies and no authentication state enters Git.

**Tech Stack:** Codex Plugin manifest JSON, Agent Skills Markdown, Python 3 standard library, PowerShell, Git, GitHub CLI.

## Global Constraints

- Create the GitHub repository as private.
- Name both the repository and Plugin `ai-hotspot-content-suite`.
- Vendor `aihot` and `khazix-writer` under the upstream MIT license and retain `Copyright (c) 2026 数字生命卡兹克`.
- Treat `publish-hotspot-content`, `toutiao-ops`, and `xiaohongshu-ops` as local original work.
- Do not bundle MCP source code, Cookie files, sessions, account data, browser profiles, generated content packages, or operation logs.
- Do not overwrite `persona.md`, knowledge-base data, or account configuration during future upstream updates.
- Tag the first uploaded version `v0.1.0`.

---

### Task 1: Scaffold the Plugin manifest

**Files:**
- Create: `.codex-plugin/plugin.json`
- Preserve: `docs/superpowers/specs/2026-07-22-ai-hotspot-content-suite-design.md`

**Interfaces:**
- Consumes: Plugin Creator scaffold scripts.
- Produces: a Plugin root accepted by `validate_plugin.py`.

- [ ] **Step 1: Run the official scaffold in an isolated temporary parent**

```powershell
python C:\Users\NeoZeng\.codex\skills\.system\plugin-creator\scripts\create_basic_plugin.py ai-hotspot-content-suite --path C:\Users\NeoZeng\Documents\Codex\2026-07-22\w\work\plugin-scaffold --with-skills
```

Expected: a valid scaffold at `work/plugin-scaffold/ai-hotspot-content-suite`.

- [ ] **Step 2: Copy only the generated manifest into the repository**

```powershell
New-Item -ItemType Directory -Force .codex-plugin
Copy-Item -LiteralPath ..\plugin-scaffold\ai-hotspot-content-suite\.codex-plugin\plugin.json -Destination .codex-plugin\plugin.json
```

- [ ] **Step 3: Set the manifest to the exact repository identity**

```json
{
  "name": "ai-hotspot-content-suite",
  "version": "0.1.0",
  "description": "AI-first Chinese hotspot research, multi-platform writing, image planning, publishing handoff, and comment operations."
}
```

- [ ] **Step 4: Validate the empty Plugin shell**

```powershell
$env:PYTHONUTF8='1'
python C:\Users\NeoZeng\.codex\skills\.system\plugin-creator\scripts\validate_plugin.py .
```

Expected: exit code 0.

- [ ] **Step 5: Commit the manifest**

```powershell
git add .codex-plugin/plugin.json
git commit -m "scaffold AI hotspot content plugin"
```

### Task 2: Vendor the five Skills safely

**Files:**
- Create: `skills/publish-hotspot-content/**`
- Create: `skills/aihot/**`
- Create: `skills/khazix-writer/**`
- Create: `skills/toutiao-ops/**`
- Create: `skills/xiaohongshu-ops/**`

**Interfaces:**
- Consumes: the five validated local Skill directories under `C:\Users\NeoZeng\.codex\skills`.
- Produces: one self-contained `skills/` tree referenced by the Plugin manifest.

- [ ] **Step 1: Copy exact Skill directories**

```powershell
$sources=@('publish-hotspot-content','aihot','khazix-writer','toutiao-ops','xiaohongshu-ops')
New-Item -ItemType Directory -Force skills
foreach($name in $sources){Copy-Item -Recurse -LiteralPath (Join-Path 'C:\Users\NeoZeng\.codex\skills' $name) -Destination (Join-Path 'skills' $name)}
```

- [ ] **Step 2: Assert only default persona and empty knowledge indexes are present**

```powershell
$unexpected=Get-ChildItem -Recurse skills -File | Where-Object {$_.FullName -match '\\knowledge-base\\(accounts|topics|patterns|actions|reviews)\\'}
if($unexpected){$unexpected.FullName; exit 1}
```

Expected: exit code 0 with no paths.

- [ ] **Step 3: Validate all five Skills**

```powershell
$env:PYTHONUTF8='1'
$validator='C:\Users\NeoZeng\.codex\skills\.system\skill-creator\scripts\quick_validate.py'
Get-ChildItem skills -Directory | ForEach-Object {python $validator $_.FullName; if($LASTEXITCODE){exit $LASTEXITCODE}}
```

Expected: five `Skill is valid!` messages.

- [ ] **Step 4: Commit the vendored Skills**

```powershell
git add skills
git commit -m "vendor hotspot publishing skills"
```

### Task 3: Add provenance, licensing, installation, and update metadata

**Files:**
- Create: `README.md`
- Create: `LICENSE`
- Create: `THIRD_PARTY_NOTICES.md`
- Create: `upstreams.json`
- Create: `.gitignore`

**Interfaces:**
- Consumes: the repository structure from Tasks 1 and 2 plus the upstream repository metadata.
- Produces: human installation instructions and machine-readable comparison metadata.

- [ ] **Step 1: Write README sections in this exact order**

```markdown
# AI Hotspot Content Suite

AI 优先的中文热点研究、微信公众号/今日头条/小红书差异化创作与发布交接 Plugin。

## 包含的 Skills
## 工作流
## 安装
## 首次使用
## 发布与授权
## 更新上游
## 安全边界
## 致谢与来源
## License
```

The installation section must cover whole-Plugin installation and copying the five `skills/` directories. The first-use example must say “先生成和校验，不要发布”.

- [ ] **Step 2: Write root MIT license for original repository content**

Use the standard MIT text with `Copyright (c) 2026 strive_qin` and keep third-party notices separate.

- [ ] **Step 3: Write third-party notice**

Include:

```markdown
## KKKKhazix/khazix-skills

- Upstream: https://github.com/KKKKhazix/khazix-skills
- Vendored paths: `skills/aihot`, `skills/khazix-writer`
- Copyright: Copyright (c) 2026 数字生命卡兹克
- License: MIT
- Changes: integrated into a multi-platform workflow; local behavior may differ from upstream.
```

Append the complete upstream MIT license text.

- [ ] **Step 4: Write machine-readable upstream metadata**

```json
{
  "schemaVersion": 1,
  "skills": {
    "aihot": {
      "type": "vendored-modified",
      "repository": "https://github.com/KKKKhazix/khazix-skills.git",
      "path": "aihot",
      "branch": "main",
      "license": "MIT",
      "upstreamCommit": "2b4a645cfdc894156ae347d897723562f719ce95"
    },
    "khazix-writer": {
      "type": "vendored-modified",
      "repository": "https://github.com/KKKKhazix/khazix-skills.git",
      "path": "khazix-writer",
      "branch": "main",
      "license": "MIT",
      "upstreamCommit": "2b4a645cfdc894156ae347d897723562f719ce95"
    },
    "publish-hotspot-content": {"type": "original"},
    "toutiao-ops": {"type": "original"},
    "xiaohongshu-ops": {"type": "original"}
  }
}
```

The recorded upstream SHA is `2b4a645cfdc894156ae347d897723562f719ce95`, resolved from `refs/heads/main` on 2026-07-22. Re-check it during implementation and update only if the branch advanced.

- [ ] **Step 5: Add ignore rules**

```gitignore
.env
.env.*
*.log
*.cookie*
*cookies*.json
*session*
*token*
*secret*
user-data/
browser-data/
outputs/
__pycache__/
*.pyc
```

- [ ] **Step 6: Parse JSON and scan documentation for placeholders**

```powershell
Get-Content -Raw -Encoding utf8 .codex-plugin\plugin.json | ConvertFrom-Json | Out-Null
Get-Content -Raw -Encoding utf8 upstreams.json | ConvertFrom-Json | Out-Null
$markers=@('TO'+'DO','TB'+'D','<res'+'olved','[TO'+'DO')
foreach($marker in $markers){if(Select-String -SimpleMatch -Quiet -LiteralPath README.md,THIRD_PARTY_NOTICES.md,upstreams.json,.codex-plugin\plugin.json -Pattern $marker){exit 1}}
```

Expected: exit code 0.

- [ ] **Step 7: Commit repository documentation**

```powershell
git add README.md LICENSE THIRD_PARTY_NOTICES.md upstreams.json .gitignore
git commit -m "document installation and upstream attribution"
```

### Task 4: Run release validation and create v0.1.0 commit

**Files:**
- Verify: entire repository

**Interfaces:**
- Consumes: complete Plugin repository.
- Produces: a clean, releasable Git commit.

- [ ] **Step 1: Validate the Plugin and every Skill**

```powershell
$env:PYTHONUTF8='1'
python C:\Users\NeoZeng\.codex\skills\.system\plugin-creator\scripts\validate_plugin.py .
$validator='C:\Users\NeoZeng\.codex\skills\.system\skill-creator\scripts\quick_validate.py'
Get-ChildItem skills -Directory | ForEach-Object {python $validator $_.FullName; if($LASTEXITCODE){exit $LASTEXITCODE}}
```

- [ ] **Step 2: Run content-package validator behavior checks**

Use a temporary package to verify one valid package exits 0 and variants with fewer than 1800 characters, fewer than three images, or fewer than four headings exit 1.

- [ ] **Step 3: Scan tracked files for credentials and personal data**

```powershell
$files=git ls-files
$badNames=$files | Where-Object {$_ -match '(?i)(cookie|session|credential|password|user-data|browser-data)'}
if($badNames){$badNames; exit 1}
if(rg -n --hidden -g '!docs/superpowers/**' -g '!README.md' -g '!THIRD_PARTY_NOTICES.md' '(?i)(api[_-]?key\s*[:=]|password\s*[:=]|cookie\s*[:=]|bearer\s+[A-Za-z0-9._-]{16,})' .){exit 1}
```

Expected: exit code 0.

- [ ] **Step 4: Check links, Git diff, and status**

```powershell
git diff --check
git status -sb
git log --oneline --decorate -5
```

Expected: no whitespace errors and a clean `main` branch.

### Task 5: Create the private GitHub repository and publish v0.1.0

**Files:**
- External: private GitHub repository `ai-hotspot-content-suite`

**Interfaces:**
- Consumes: clean local `main` branch.
- Produces: private GitHub repository, pushed main branch, tag, and release.

- [ ] **Step 1: Install and authenticate GitHub CLI if necessary**

```powershell
winget install --id GitHub.cli --exact --source winget
gh auth status
```

If unauthenticated, run `gh auth login --web`; pause only for the protected browser authorization.

- [ ] **Step 2: Confirm repository does not already exist**

```powershell
$owner=gh api user --jq .login
gh repo view ($owner+'/ai-hotspot-content-suite')
```

Expected: not found. If it exists, stop without overwriting.

- [ ] **Step 3: Create and push the private repository**

```powershell
gh repo create ai-hotspot-content-suite --private --source . --remote origin --push --description "AI-first Chinese hotspot research and multi-platform publishing Codex Plugin"
```

- [ ] **Step 4: Tag and create the first release**

```powershell
git tag -a v0.1.0 -m "AI Hotspot Content Suite v0.1.0"
git push origin v0.1.0
gh release create v0.1.0 --title "AI Hotspot Content Suite v0.1.0" --notes "Initial private release of the five-Skill Codex Plugin bundle."
```

- [ ] **Step 5: Verify remote state**

```powershell
gh repo view --json nameWithOwner,visibility,defaultBranchRef,url
gh release view v0.1.0 --json tagName,isDraft,url
git ls-remote --heads --tags origin
```

Expected: `visibility` is `PRIVATE`, default branch is `main`, release is not a draft, and remote contains `refs/heads/main` and `refs/tags/v0.1.0`.
