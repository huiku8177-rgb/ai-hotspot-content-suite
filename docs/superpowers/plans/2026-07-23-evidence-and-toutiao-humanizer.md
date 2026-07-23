# Evidence Quality and Toutiao Humanizer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a machine-validated evidence ledger, derive `research.md` from it, run the full Humanizer only on Toutiao drafts, reject fact drift, and publish a clean article without internal evidence metadata.

**Architecture:** `evidence.json` becomes the canonical machine-readable ledger and `research.md` its deterministic human-readable rendering. A Toutiao-only adapter invokes the vendored Humanizer v2.9.1 in Embedded mode, then the package validator checks evidence IDs and platform structure. A separate publishing sanitizer removes internal HTML comments and evidence IDs before platform submission.

**Tech Stack:** Python 3 standard library, `unittest`, Markdown, JSON, Codex Agent Skills, Git.

## Global Constraints

- Humanizer handles only `toutiao.md`; it never rewrites `evidence.json`, `research.md`, `wechat.md`, or `xiaohongshu.md`.
- Rule precedence is evidence ledger, Toutiao platform contract, user voice, then Humanizer heuristics.
- Every key fact requires one primary source and two independent corroborating sources with distinct `independenceGroup` values.
- AI HOT, hot lists, and search-result snippets remain discovery signals and cannot satisfy evidence requirements.
- Final platform text must contain no internal HTML comments, `Fxxx`/`Qxxx` trace IDs, evidence ledger, research report, or raw source list.
- Humanizer is vendored from `blader/humanizer` version `2.9.1`, commit `523374dee72d67c7b2b5f858ea0094ffda49c3ac`, under MIT.
- No external Python packages are added.

## File Map

- `skills/publish-hotspot-content/scripts/evidence_contract.py`: load and structurally validate the canonical evidence ledger.
- `skills/publish-hotspot-content/scripts/render_research.py`: deterministically render `research.md` from validated evidence.
- `skills/publish-hotspot-content/scripts/prepare_publish_body.py`: strip internal metadata and reject leaks before publishing.
- `skills/publish-hotspot-content/scripts/validate_package.py`: orchestrate evidence, traceability, Toutiao, image, and package checks.
- `skills/publish-hotspot-content/assets/article-package-template/evidence.json`: canonical ledger template.
- `skills/publish-hotspot-content/assets/article-package-template/research.md`: generated-report notice and expected headings.
- `skills/publish-hotspot-content/assets/article-package-template/toutiao.md`: internal evidence trace examples.
- `skills/publish-hotspot-content/references/research-contract.md`: researcher/verifier responsibilities and evidence rules.
- `skills/publish-hotspot-content/references/toutiao-humanization.md`: Humanizer adapter and precedence rules.
- `skills/publish-hotspot-content/references/toutiao-writing.md`: require evidence IDs and post-Humanizer validation.
- `skills/publish-hotspot-content/references/output-contract.md`: add `evidence.json`.
- `skills/publish-hotspot-content/references/platform-handoff.md`: require sanitized publishing text.
- `skills/humanizer/SKILL.md`: unmodified upstream runtime skill.
- `tests/test_evidence_contract.py`: evidence hard-gate tests.
- `tests/test_render_research.py`: deterministic report tests.
- `tests/test_validate_package.py`: package integration and traceability tests.
- `tests/test_humanizer_workflow_contract.py`: routing, ordering, and attribution tests.
- `tests/test_prepare_publish_body.py`: publishing sanitizer tests.
- `.codex-plugin/plugin.json`, `README.md`, `upstreams.json`, `THIRD_PARTY_NOTICES.md`: release metadata and attribution.

---

### Task 1: Canonical evidence ledger and hard gates

**Files:**
- Create: `skills/publish-hotspot-content/scripts/evidence_contract.py`
- Create: `skills/publish-hotspot-content/assets/article-package-template/evidence.json`
- Create: `tests/test_evidence_contract.py`

**Interfaces:**
- Produces: `load_evidence(path: Path) -> dict[str, object]`
- Produces: `validate_evidence(document: object) -> tuple[list[str], list[str]]`
- Produces IDs with patterns `S\d{3}`, `F\d{3}`, `Q\d{3}`, `I\d{3}`, and `U\d{3}`.

- [ ] **Step 1: Write the failing evidence tests**

Create tests that use this minimal valid ledger shape:

```python
def valid_evidence() -> dict[str, object]:
    sources = []
    for number, group in ((1, "official"), (2, "media-a"), (3, "media-b")):
        sources.append(
            {
                "id": f"S{number:03d}",
                "title": f"来源{number}",
                "publisher": f"发布方{number}",
                "url": f"https://example.com/source-{number}",
                "publishedAt": "2026-07-23T08:00:00+08:00",
                "retrievedAt": "2026-07-23T09:00:00+08:00",
                "kind": "primary" if number == 1 else "media",
                "independenceGroup": group,
                "evidenceExcerpt": f"支持事实的最短证据片段{number}",
            }
        )
    return {
        "schemaVersion": 1,
        "topic": {
            "title": "测试选题",
            "angle": "测试角度",
            "baseScore": 24,
            "aiPriorityScore": 3,
            "selectionReason": "信息可核验且具有读者价值",
        },
        "collection": {
            "startedAt": "2026-07-23T07:00:00+08:00",
            "cutoffAt": "2026-07-23T09:00:00+08:00",
            "aihotCandidates": 8,
            "generalCandidates": 2,
            "deduplication": "按主体、时间和关键动作去重",
        },
        "sources": sources,
        "timeline": [
            {
                "occurredAt": "2026-07-23T08:00:00+08:00",
                "event": "官方发布事件",
                "factIds": ["F001"],
            }
        ],
        "facts": [
            {
                "id": "F001",
                "claim": "官方在指定时间发布事件",
                "importance": "key",
                "status": "verified",
                "primarySourceId": "S001",
                "corroboratingSourceIds": ["S002", "S003"],
            }
        ],
        "quotes": [],
        "inferences": [],
        "uncertainties": [],
        "platformBriefs": {
            "wechat": {"readerTask": "理解背景", "promise": "获得完整解释", "direction": "长文"},
            "toutiao": {"readerTask": "快速了解", "promise": "获得事实和判断", "direction": "信息流"},
            "xiaohongshu": {"readerTask": "快速浏览", "promise": "获得一个观点", "direction": "图片卡"},
        },
    }
```

Add tests named:

```python
def test_accepts_complete_key_fact_coverage()
def test_rejects_missing_primary_source()
def test_rejects_fewer_than_two_corroborating_sources()
def test_rejects_sources_from_same_independence_group()
def test_rejects_duplicate_ids()
def test_rejects_invalid_url_or_timestamp()
def test_rejects_unknown_fact_reference()
def test_rejects_unresolved_high_risk_uncertainty()
def test_warns_when_evidence_excerpt_exceeds_300_characters()
```

- [ ] **Step 2: Run the tests and verify RED**

Run:

```powershell
python -m unittest tests.test_evidence_contract -v
```

Expected: import failure for `evidence_contract` because the module does not exist.

- [ ] **Step 3: Implement the evidence validator**

Implement `evidence_contract.py` with only standard-library imports. Validate required top-level keys, field types, unique IDs, HTTPS/HTTP URLs, ISO-8601 timestamps, cross-references, key-fact source counts, source independence, and unresolved high-risk uncertainties. Reject hosts ending in `.invalid` so the packaged example ledger cannot pass before replacement.

The public interface must be:

```python
def load_evidence(path: Path) -> dict[str, object]:
    with path.open("r", encoding="utf-8") as handle:
        document = json.load(handle)
    if not isinstance(document, dict):
        raise ValueError("evidence.json 顶层必须是对象")
    return document


def validate_evidence(document: object) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(document, dict):
        return ["evidence.json 顶层必须是对象"], warnings
    # Build ID indexes first, then validate every reference against them.
    # A key fact passes only when primary plus two corroborating sources
    # resolve to three distinct independenceGroup values.
    return errors, warnings
```

The implementation must emit stable Chinese messages containing the failing ID and field name so integration tests can assert exact failure categories.

- [ ] **Step 4: Add the complete evidence template**

Create `evidence.json` with every top-level collection present, one documented example object per collection, and placeholder values compatible with the repository’s placeholder rejection. Use identifiers `S001`, `F001`, `Q001`, `I001`, and `U001`; use `https://example.invalid/` URLs so an unfilled template cannot pass validation.

- [ ] **Step 5: Run evidence tests and verify GREEN**

Run:

```powershell
python -m unittest tests.test_evidence_contract -v
```

Expected: all evidence-contract tests pass.

- [ ] **Step 6: Commit the evidence contract**

```powershell
git add skills/publish-hotspot-content/scripts/evidence_contract.py skills/publish-hotspot-content/assets/article-package-template/evidence.json tests/test_evidence_contract.py
git commit -m "feat: add validated evidence ledger"
```

---

### Task 2: Deterministic `research.md` rendering

**Files:**
- Create: `skills/publish-hotspot-content/scripts/render_research.py`
- Modify: `skills/publish-hotspot-content/assets/article-package-template/research.md`
- Modify: `skills/publish-hotspot-content/references/research-contract.md`
- Create: `tests/test_render_research.py`

**Interfaces:**
- Consumes: validated ledger from `load_evidence()` and `validate_evidence()`.
- Produces: `render_research(evidence: dict[str, object]) -> str`.
- CLI: `python render_research.py evidence.json research.md`.

- [ ] **Step 1: Write failing renderer tests**

Assert that rendered Markdown contains:

```python
self.assertIn("# 研究底稿", markdown)
self.assertIn("信息截止时间：2026-07-23T09:00:00+08:00", markdown)
self.assertIn("| F001 | 官方在指定时间发布事件 |", markdown)
self.assertIn("S001", markdown)
self.assertIn("## 引语", markdown)
self.assertIn("## 推断与依据", markdown)
self.assertIn("## 不确定信息和风险", markdown)
self.assertIn("## 三平台改写方向", markdown)
```

Add a CLI test that feeds invalid evidence and expects exit code `1` without writing `research.md`.

- [ ] **Step 2: Run the tests and verify RED**

Run:

```powershell
python -m unittest tests.test_render_research -v
```

Expected: import failure for `render_research`.

- [ ] **Step 3: Implement deterministic rendering**

Render sections in this fixed order:

```text
# 研究底稿
选题元数据
## 候选池与去重
## 时间线
## 已核验事实与来源
## 引语
## 推断与依据
## 不确定信息和风险
## 三平台改写方向
```

Sort IDs numerically, escape Markdown table pipes, and never copy full source pages. The CLI must validate before rendering, print every `WARN` and `FAIL`, and write UTF-8 only when no errors exist.

- [ ] **Step 4: Update the research contract**

Document the researcher pass, isolated verifier pass, source-independence rule, 300-character evidence-excerpt warning, semantic-verification limitation, and the requirement that `research.md` is generated from `evidence.json`.

- [ ] **Step 5: Run renderer and evidence tests**

Run:

```powershell
python -m unittest tests.test_evidence_contract tests.test_render_research -v
```

Expected: all tests pass.

- [ ] **Step 6: Commit the renderer**

```powershell
git add skills/publish-hotspot-content/scripts/render_research.py skills/publish-hotspot-content/assets/article-package-template/research.md skills/publish-hotspot-content/references/research-contract.md tests/test_render_research.py
git commit -m "feat: render research report from evidence"
```

---

### Task 3: Package validation and article traceability

**Files:**
- Modify: `skills/publish-hotspot-content/scripts/validate_package.py`
- Modify: `skills/publish-hotspot-content/assets/article-package-template/toutiao.md`
- Modify: `skills/publish-hotspot-content/references/output-contract.md`
- Modify: `tests/test_validate_package.py`

**Interfaces:**
- Consumes: `evidence.json`, `research.md`, and trace comments in `toutiao.md`.
- Trace syntax: `<!-- evidence: F001,F003,Q002 -->`.
- Produces: existing `(errors, warnings)` package result with evidence failures included.

- [ ] **Step 1: Extend package tests first**

Update `make_package()` to write a valid `evidence.json`, generate `research.md`, and place one valid trace comment after each `##` heading. Add:

```python
def test_rejects_missing_evidence_json()
def test_rejects_unknown_toutiao_evidence_id()
def test_rejects_toutiao_section_without_evidence_trace()
def test_rejects_research_report_that_does_not_match_rendered_evidence()
def test_accepts_internal_trace_comments_without_counting_them_as_visible_text()
```

- [ ] **Step 2: Run the integration tests and verify RED**

Run:

```powershell
python -m unittest tests.test_validate_package -v
```

Expected: the new tests fail because `evidence.json` and trace comments are not validated.

- [ ] **Step 3: Integrate evidence and trace checks**

Add `evidence.json` to `REQUIRED_FILES`. Import the evidence validator and renderer from the script directory. Reject packages when:

```text
evidence.json is invalid
research.md differs from render_research(evidence)
a Toutiao H2 section lacks an evidence comment
a trace ID does not exist in facts or quotes
the evidence comment is outside its associated H2 section
```

Continue stripping HTML comments before visible-length calculation.

- [ ] **Step 4: Update templates and output contract**

Add `evidence.json` to the output tree. Put an `<!-- evidence: F001 -->` example under every Toutiao H2 heading. State that the comments remain in the content package for audit but are removed from platform text.

- [ ] **Step 5: Run all package tests**

Run:

```powershell
python -m unittest tests.test_evidence_contract tests.test_render_research tests.test_validate_package -v
```

Expected: all tests pass.

- [ ] **Step 6: Commit package traceability**

```powershell
git add skills/publish-hotspot-content/scripts/validate_package.py skills/publish-hotspot-content/assets/article-package-template/toutiao.md skills/publish-hotspot-content/references/output-contract.md tests/test_validate_package.py
git commit -m "feat: enforce evidence traceability"
```

---

### Task 4: Vendor Humanizer and route only Toutiao through it

**Files:**
- Create: `skills/humanizer/SKILL.md`
- Create: `skills/publish-hotspot-content/references/toutiao-humanization.md`
- Modify: `skills/publish-hotspot-content/SKILL.md`
- Modify: `skills/publish-hotspot-content/references/toutiao-writing.md`
- Create: `tests/test_humanizer_workflow_contract.py`

**Interfaces:**
- Consumes: a structurally valid `toutiao.md` draft and its evidence ledger.
- Invokes: `$humanizer` in Embedded mode.
- Produces: final Toutiao prose only; the caller restores and verifies internal metadata.

- [ ] **Step 1: Write routing tests before vendoring**

Tests must assert:

```python
self.assertIn("REQUIRED SUB-SKILL", workflow)
self.assertIn("$humanizer", workflow)
self.assertLess(workflow.index("原生改写三平台稿"), workflow.index("$humanizer"))
self.assertLess(workflow.index("$humanizer"), workflow.index("生成并嵌入图片"))
self.assertIn("事实底稿 > 今日头条平台契约 > 用户文风 > Humanizer", adapter)
self.assertIn("Embedded", adapter)
self.assertIn("微信和小红书不调用", adapter)
self.assertIn('version: "2.9.1"', humanizer)
self.assertIn("license: MIT", humanizer)
```

- [ ] **Step 2: Run routing tests and verify RED**

Run:

```powershell
python -m unittest tests.test_humanizer_workflow_contract -v
```

Expected: failures for missing Humanizer files and routing text.

- [ ] **Step 3: Vendor the upstream Skill exactly**

Copy `SKILL.md` from commit `523374dee72d67c7b2b5f858ea0094ffda49c3ac` without changing its runtime instructions. Verify that its metadata is version `2.9.1`, license is MIT, and Git blob SHA is `0a402758572f7e016130f9554578c7bbb64f58b0`.

- [ ] **Step 4: Add the Toutiao adapter**

The adapter must require this order:

```text
snapshot title, headings, links, trace comments, and allowed facts
invoke $humanizer in Embedded mode
audit the rewrite for still-obvious AI patterns
compare every factual claim with Fxxx/Qxxx
restore protected metadata
rerun package validation
```

It must explicitly preserve information-bearing lists, 4–6 H2 headings, native-topic candidates, necessary short emphasis, and user voice. It must reject invented first-person experience and treat any new fact as a failed rewrite.

- [ ] **Step 5: Wire the main workflow**

Insert a required `### 5. 今日头条人味润色与事实复检` stage after platform-native drafts and before image generation. Renumber image and delivery stages. Do not add Humanizer to the WeChat or Xiaohongshu bullets.

- [ ] **Step 6: Run routing tests**

Run:

```powershell
python -m unittest tests.test_humanizer_workflow_contract -v
```

Expected: all tests pass.

- [ ] **Step 7: Commit Humanizer integration**

```powershell
git add skills/humanizer/SKILL.md skills/publish-hotspot-content/SKILL.md skills/publish-hotspot-content/references/toutiao-humanization.md skills/publish-hotspot-content/references/toutiao-writing.md tests/test_humanizer_workflow_contract.py
git commit -m "feat: humanize verified Toutiao drafts"
```

---

### Task 5: Clean publishing body

**Files:**
- Create: `skills/publish-hotspot-content/scripts/prepare_publish_body.py`
- Modify: `skills/publish-hotspot-content/references/platform-handoff.md`
- Create: `tests/test_prepare_publish_body.py`

**Interfaces:**
- Produces: `clean_publish_body(markdown: str) -> str`.
- CLI: `python prepare_publish_body.py toutiao.md publish/toutiao.md`.

- [ ] **Step 1: Write failing sanitizer tests**

Use input containing title-candidate comments, `<!-- evidence: F001,Q001 -->`, a normal attributed sentence, a native-topic candidate, and ordinary Markdown. Assert:

```python
self.assertNotIn("<!--", cleaned)
self.assertNotRegex(cleaned, r"\b[FSQIU]\d{3}\b")
self.assertNotIn("原始信源清单", cleaned)
self.assertIn("根据公司公告", cleaned)
self.assertIn("#人工智能", cleaned)
self.assertIn("## 事实", cleaned)
```

Add a CLI test that refuses to overwrite the source path and a leak test that raises `ValueError` if an internal ID remains after cleaning.

- [ ] **Step 2: Run tests and verify RED**

Run:

```powershell
python -m unittest tests.test_prepare_publish_body -v
```

Expected: import failure for `prepare_publish_body`.

- [ ] **Step 3: Implement the sanitizer**

Remove all HTML comments with a DOTALL expression, remove internal source-list sections when explicitly marked `<!-- internal-sources:start -->` and `<!-- internal-sources:end -->`, normalize more than three blank lines to two, then scan for internal ID patterns. Preserve visible attribution, headings, native-topic candidate text, Markdown links deliberately placed in the public article, and image references.

The CLI must resolve both paths and reject identical source and output paths before writing UTF-8.

- [ ] **Step 4: Update platform handoff**

Require the sanitizer after final package validation and before calling `toutiao-ops`. State that `evidence.json` and `research.md` are never uploaded and that the original auditable `toutiao.md` remains unchanged.

- [ ] **Step 5: Run sanitizer tests**

Run:

```powershell
python -m unittest tests.test_prepare_publish_body -v
```

Expected: all tests pass.

- [ ] **Step 6: Commit publishing sanitation**

```powershell
git add skills/publish-hotspot-content/scripts/prepare_publish_body.py skills/publish-hotspot-content/references/platform-handoff.md tests/test_prepare_publish_body.py
git commit -m "feat: sanitize Toutiao publishing body"
```

---

### Task 6: Attribution, release metadata, and documentation

**Files:**
- Modify: `.codex-plugin/plugin.json`
- Modify: `README.md`
- Modify: `upstreams.json`
- Modify: `THIRD_PARTY_NOTICES.md`
- Modify: `docs/superpowers/specs/2026-07-23-toutiao-humanizer-integration-design.md`
- Create: `tests/test_upstream_attribution.py`

**Interfaces:**
- Records Humanizer version `2.9.1`, commit `523374dee72d67c7b2b5f858ea0094ffda49c3ac`, MIT, and vendored path `skills/humanizer`.
- Releases Plugin version `0.2.0`.

- [ ] **Step 1: Add failing attribution tests**

Assert that `upstreams.json` parses and contains:

```python
humanizer = upstreams["skills"]["humanizer"]
self.assertEqual(humanizer["type"], "vendored-unmodified")
self.assertEqual(humanizer["license"], "MIT")
self.assertEqual(
    humanizer["upstreamCommit"],
    "523374dee72d67c7b2b5f858ea0094ffda49c3ac",
)
self.assertEqual(humanizer["path"], "SKILL.md")
```

Also assert the copyright line `Copyright (c) 2025 Siqi Chen`, the upstream URL, the full MIT grant paragraph, README acknowledgment, and Plugin version `0.2.0`.

- [ ] **Step 2: Run attribution tests and verify RED**

Run:

```powershell
python -m unittest tests.test_upstream_attribution -v
```

Expected: failures because Humanizer is not recorded.

- [ ] **Step 3: Update metadata and notices**

Add the exact upstream record, append the complete Humanizer MIT license block, list Humanizer as the sixth Skill, correct README’s discovery ratio from `70%/30%` to `80%/20%`, document `evidence.json`, and describe the clean publishing derivative.

Set `.codex-plugin/plugin.json` to version `0.2.0`; add `humanizer` and `fact-checking` keywords without changing the repository or author.

- [ ] **Step 4: Align the design document**

Ensure the design uses `evidence.json` as canonical truth, says `research.md` is rendered, limits Humanizer to Toutiao, and requires publishing sanitation. Remove any remaining statement that calls `research.md` the sole machine-readable source.

- [ ] **Step 5: Run attribution tests**

Run:

```powershell
python -m unittest tests.test_upstream_attribution -v
```

Expected: all tests pass.

- [ ] **Step 6: Commit documentation and release metadata**

```powershell
git add .codex-plugin/plugin.json README.md upstreams.json THIRD_PARTY_NOTICES.md docs/superpowers/specs/2026-07-23-toutiao-humanizer-integration-design.md tests/test_upstream_attribution.py
git commit -m "docs: record Humanizer and evidence workflow"
```

---

### Task 7: Full validation, local Skill sync, and GitHub publication

**Files:**
- Modify mechanically: `C:\Users\NeoZeng\.codex\skills\publish-hotspot-content\`
- Create mechanically: `C:\Users\NeoZeng\.codex\skills\humanizer\`
- Verify: entire repository.

**Interfaces:**
- Local Skills must byte-match their repository counterparts after tests pass.
- GitHub default branch `main` must contain the verified `0.2.0` state.

- [ ] **Step 1: Run the complete unit suite**

```powershell
python -m unittest discover -s tests -v
```

Expected: all tests pass with no tracebacks.

- [ ] **Step 2: Validate every Skill and the Plugin**

```powershell
$validator='C:\Users\NeoZeng\.codex\skills\.system\skill-creator\scripts\quick_validate.py'
Get-ChildItem -LiteralPath '.\skills' -Directory | ForEach-Object { python $validator $_.FullName }
python 'C:\Users\NeoZeng\.codex\skills\.system\plugin-creator\scripts\validate_plugin.py' .
```

Expected: every Skill reports valid and Plugin validation exits `0`.

- [ ] **Step 3: Run repository hygiene checks**

```powershell
git diff --check
rg -n 'TBD|TODO|待填写|example\.invalid|sk-[A-Za-z0-9]|cookie|password|secret' skills README.md upstreams.json THIRD_PARTY_NOTICES.md
```

Expected: only intentional template placeholders inside `assets/article-package-template` appear; no credentials or unresolved implementation markers appear elsewhere.

- [ ] **Step 4: Sync verified Skills locally**

Resolve and verify these exact targets before copying:

```text
C:\Users\NeoZeng\.codex\skills\publish-hotspot-content
C:\Users\NeoZeng\.codex\skills\humanizer
```

Copy the repository directories mechanically, then run `quick_validate.py` on both local targets. Compare recursive file hashes and require no differences.

- [ ] **Step 5: Commit the plan and any final verification-only fixes**

```powershell
git add docs/superpowers/plans/2026-07-23-evidence-and-toutiao-humanizer.md
git commit -m "docs: plan evidence and Humanizer rollout"
```

If the plan was committed before implementation, this step becomes a clean-status check and must not create an empty commit.

- [ ] **Step 6: Push the feature branch**

```powershell
git push origin agent/evidence-humanizer-v020
```

Expected: the current feature branch `agent/evidence-humanizer-v020` advances to the local HEAD.

- [ ] **Step 7: Fast-forward `main` and push**

Only after `git status --short` is empty:

```powershell
git switch main
git pull --ff-only origin main
git merge --ff-only agent/evidence-humanizer-v020
git push origin main
```

Expected: `main` advances without a merge commit or conflict.

- [ ] **Step 8: Read back GitHub state**

Verify the default branch is `main`, Plugin version is `0.2.0`, `skills/humanizer/SKILL.md` exists, README contains the evidence workflow, and the remote main SHA equals local `git rev-parse HEAD`.
