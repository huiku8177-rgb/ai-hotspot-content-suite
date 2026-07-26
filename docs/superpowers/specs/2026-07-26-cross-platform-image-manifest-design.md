# Cross-platform Image Manifest Design

**Date:** 2026-07-26

**Target release:** `ai-hotspot-content-suite` v0.3.0

**Dependency:** `generic-image-provider-mcp` v1.0.0

**Status:** Approved design; implementation plan: [Cross-platform Image Manifest](../plans/2026-07-26-cross-platform-image-manifest.md)

## 1. Purpose

Make image planning, generation, Markdown placement, package validation, and publication verification one traceable contract across WeChat, Toutiao, and Xiaohongshu.

The canonical ledger is `image-manifest.json`. Markdown remains the human-readable publishing artifact, but comments or prose in Markdown no longer determine whether an image requirement has been satisfied.

## 2. Goals

- Plan images before generation from the approved article outline.
- Represent every cover, body image, and Xiaohongshu card in one machine-readable manifest.
- Generate local files through the generic image-provider MCP.
- Bind each body image to a stable paragraph anchor.
- Require exact agreement among the manifest, local files, Markdown, and publication result.
- Enforce different image rules for each platform.
- Prevent auto-publication when required imagery is missing or unverifiable.
- Preserve the existing research, evidence, writing, Humanizer, and publishing boundaries.

## 3. Non-goals

- Moving topic selection or prose generation into the image MCP.
- Asking Humanizer to rewrite research facts, manifest data, image prompts, or alt text.
- Treating remote image URLs as package artifacts.
- Requiring identical images or image counts across platforms.
- Letting a publishing adapter silently reorder, drop, or replace images.
- Storing platform cookies, provider credentials, or publication tokens in a content package.

## 4. End-to-end flow

```text
research.md + evidence.json
          ↓
approved platform outlines
          ↓
image-manifest.json (planned)
          ↓
generic image-provider MCP
          ↓
validated local image files (generated)
          ↓
wechat.md / toutiao.md / xiaohongshu.md (embedded)
          ↓
package validation (verified)
          ↓
platform adapters
          ↓
publish-status.md + machine-readable publication evidence (published)
```

The content suite owns visual intent and platform requirements. The MCP owns safe generation and local persistence. Platform adapters consume a validated package and report what was actually published.

## 5. Package layout

Each article package adds the canonical manifest and platform-scoped image directories:

```text
article-package/
├── research.md
├── evidence.json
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

Only package-relative forward-slash paths are stored in the manifest and Markdown. Absolute paths exist only at the MCP call boundary.

## 6. Canonical manifest

`image-manifest.json` uses `schemaVersion: 1`.

```json
{
  "schemaVersion": 1,
  "topicSlug": "openai-new-model",
  "visualTheme": {
    "style": "editorial technology illustration",
    "palette": ["#111827", "#2563EB", "#F9FAFB"],
    "avoid": ["provider logos", "fake interface text", "watermarks"]
  },
  "generator": {
    "repository": "https://github.com/huiku8177-rgb/generic-image-provider-mcp",
    "version": "1.0.0",
    "commit": "0123456789abcdef0123456789abcdef01234567"
  },
  "images": [
    {
      "id": "toutiao-body-01",
      "platform": "toutiao",
      "kind": "body",
      "file": "images/toutiao/toutiao-body-01.png",
      "anchor": {
        "sectionId": "impact",
        "afterParagraph": 2,
        "textSha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
      },
      "role": "Explain why the release changes the competitive landscape",
      "alt": "AI model competition shifts from benchmark scores to product delivery",
      "prompt": "Editorial technology illustration showing a changing competitive landscape",
      "targetSize": {
        "width": 1536,
        "height": 1024
      },
      "status": "generated",
      "width": 1536,
      "height": 1024,
      "bytes": 1843250,
      "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
    }
  ],
  "exceptions": []
}
```

### 6.1 Top-level fields

- `schemaVersion`: integer, exactly `1`.
- `topicSlug`: lowercase ASCII letters, digits, and hyphens; 3–80 characters.
- `visualTheme`: one coherent style, palette, and explicit avoid-list for the package.
- `generator`: present after generation and pinned to the MCP repository, semantic version, and commit.
- `images`: ordered list. Its order is canonical within each platform.
- `exceptions`: explicit, reviewable deviations such as an image-free Toutiao article.

### 6.2 Image entry fields

- `id`: unique, stable identifier matching `^(wechat|toutiao|xiaohongshu)-(cover|body|card)-[0-9]{2}$`.
- `platform`: enum `wechat`, `toutiao`, or `xiaohongshu`.
- `kind`: enum `cover`, `body`, or `card`.
- `file`: unique package-relative path below `images/<platform>/`; remote URLs and `..` are forbidden.
- `anchor`: required for `body`, omitted for `cover` and `card`.
- `ordinal`: required for `card`, omitted for `cover` and `body`; one-based and contiguous within the platform.
- `role`: concise editorial purpose, 1–300 characters.
- `alt`: concrete accessible description, 1–300 characters.
- `prompt`: provider-neutral generation prompt, 1–4000 characters.
- `targetSize`: integer `width` and `height`, each 256–4096.
- `status`: enum `planned`, `generated`, `embedded`, `verified`, or `published`.
- `width`, `height`, `bytes`, and `sha256`: absent while planned; required from `generated` onward.

### 6.3 Anchor contract

For a body image, an anchor identifies the exact placement after a paragraph:

- `sectionId`: stable ASCII identifier written into the platform document's internal structure.
- `afterParagraph`: one-based paragraph number within that section.
- `textSha256`: SHA-256 of the normalized target paragraph.

Paragraph normalization converts CRLF to LF, trims leading and trailing whitespace, and collapses internal whitespace runs to one ASCII space. It does not lowercase or remove punctuation.

A body image is correctly embedded only when it immediately follows the anchored paragraph, ignoring one optional blank line. A section-level or "place near this topic" instruction is insufficient. Xiaohongshu cards use `ordinal` because their canonical placement is the carousel sequence, not a prose paragraph.

## 7. State transitions

The permitted lifecycle is:

```text
planned → generated → embedded → verified → published
```

- `planned`: editorial fields and target size exist; artifact fields do not.
- `generated`: a local file exists and its dimensions, byte count, and SHA-256 match the manifest.
- `embedded`: a body image appears once at its anchor, a card appears once at its carousel ordinal, or a cover is bound once to the platform handoff's cover slot.
- `verified`: package validation confirms all manifest, file, and Markdown invariants.
- `published`: the adapter confirms the platform received the expected image in the expected order.

Transitions cannot skip a state. A content edit that changes an anchored paragraph returns affected entries to `generated`; regeneration is unnecessary if the file itself is unchanged. A changed image file returns the entry to `planned` unless its new artifact metadata is deliberately accepted.

## 8. Platform rules

### 8.1 WeChat

- Exactly one cover image.
- Two to four body images for a normal long-form article.
- Body images are distributed across the argument instead of stacked at the top.
- The publishing adapter may use the cover outside the Markdown body, but must report that placement.

### 8.2 Toutiao

- Exactly one cover image.
- Body-image count is adaptive:
  - under 1200 Chinese characters: one to two;
  - 1200–2499 Chinese characters: two to three;
  - 2500 or more Chinese characters: three to five.
- Character count includes CJK unified ideographs in visible body prose after internal metadata, headings, image syntax, links, and HTML comments are removed.
- Images must support facts, mechanisms, comparisons, or pacing; decorative duplication is rejected.
- An image-free exception requires:
  - `type: "toutiao-no-body-images"`;
  - a non-empty factual reason;
  - `humanReviewRequired: true`;
  - `approvedBy` and `approvedAt` before publication.
- An unapproved exception is a hard auto-publication failure.

### 8.3 Xiaohongshu

- Exactly one 3:4 cover.
- Four to seven 3:4 cards.
- One post keeps one core point.
- Cards carry structured information; the body text carries context, viewpoint, emotion, and interaction.
- Card order in the manifest is the required carousel order.

## 9. Planning and generation workflow

After platform outlines are approved, `publish-hotspot-content`:

1. Defines one package-wide visual theme without copying a living artist's style.
2. Plans platform-specific covers, body images, and cards.
3. Writes all entries with `status: "planned"`.
4. Validates the manifest before spending provider quota.
5. Calls the MCP once per entry using:
   - an absolute allowlisted `output_dir`;
   - the basename from `file`;
   - dimensions from `targetSize`;
   - the manifest prompt.
6. Copies the MCP result fields into the entry and advances it to `generated`.
7. Stops on any failed entry. It does not pretend a partial image set is complete.

The MCP version and commit are recorded once generation begins. Mixed generator versions inside one package are forbidden unless an explicit migration regenerates the whole set.

## 10. Markdown embedding

The suite embeds local package-relative paths:

```markdown
![AI model competition shifts from benchmark scores to product delivery](images/toutiao/toutiao-body-01.png)
```

For each platform body and card set:

- every non-cover manifest entry appears exactly once;
- every Markdown image maps to exactly one manifest entry;
- the alt text, file path, body anchor or card ordinal, and order match exactly;
- remote URLs, data URLs, absolute paths, and undeclared extra images fail validation;
- image syntax inside fenced code blocks is ignored as content and fails to satisfy an entry;
- collecting image-plan comments at the top does not satisfy placement.

Human-readable planning comments may be rendered from the manifest for editorial convenience, but validators never treat those comments as canonical input. Cover entries are validated through the platform handoff cover slot instead of requiring a body image tag.

## 11. Validation architecture

Add `skills/publish-hotspot-content/scripts/image_contract.py` as the single implementation of manifest parsing and image invariants. `validate_package.py` imports it instead of applying independent regular expressions.

Validation has four stages:

1. **Schema:** required fields, enums, IDs, unique paths, state-compatible fields, and platform directory boundaries.
2. **Artifacts:** file existence, supported signature, decoded dimensions, byte count, and SHA-256.
3. **Documents:** Markdown image mapping, alt text, anchor paragraph, order, fenced-code exclusion, and extra-image rejection.
4. **Publication readiness:** all required entries are `verified`, platform rules pass, and exceptions have human approval.

Any mismatch in path, dimensions, byte count, hash, alt text, order, or anchor is a hard failure. Warnings are reserved for non-contractual editorial guidance and cannot make an invalid package publishable.

The existing permissive image-plan regular expressions are removed. Local experimental adaptive-image changes are ported intentionally; cache files and generated bytecode are not copied.

## 12. Publication verification

Each platform adapter receives only a validated platform document plus the platform's ordered manifest entries.

After publication it records these fields in `publication-evidence.json`:

- platform and content ID;
- publication timestamp;
- manifest image ID;
- expected ordinal;
- platform-observed ordinal;
- platform asset identifier or sanitized public URL when available;
- verification status and bounded diagnostic message.

`publish-status.md` is the readable summary derived from this evidence. Publication evidence contains no cookies, authorization headers, API keys, or private upload URLs.

The adapter advances an entry to `published` only after the observed order matches the manifest. If the platform strips or reorders images, publication may have succeeded operationally but package completion fails and requires review.

## 13. Interaction with existing workflow

- `research.md` and `evidence.json` remain the factual foundation.
- `khazix-writer` and platform writing references remain responsible for prose structure and audience fit.
- Humanizer runs on eligible Toutiao prose after the factual draft, not on research records, evidence, manifest fields, alt text, prompts, image paths, topic tags, or publication evidence.
- `prepare_publish_body.py` must preserve manifest-bound image placement while removing internal-only metadata.
- `toutiao-ops` and `xiaohongshu-ops` publish only after the shared package validator succeeds.

## 14. Tests

Add unit fixtures and tests for:

- valid manifest parsing and lifecycle transitions;
- invalid schema version, duplicate ID, duplicate file, wrong platform directory, remote path, absolute path, and traversal;
- cover/body/card constraints for all three platforms;
- Toutiao adaptive body-image thresholds;
- image-free Toutiao exception with missing reason, review, approver, or timestamp;
- exact Markdown-to-manifest mapping;
- images moved to the document top;
- meaningless plan payloads;
- image syntax inside fenced code;
- missing, duplicate, remote, and undeclared images;
- anchor paragraph number, normalized-text hash, and order drift;
- file signature, dimensions, byte count, and SHA-256 drift;
- invalid lifecycle skip or stale artifact metadata;
- publication order mismatch;
- preservation of images by `prepare_publish_body.py`;
- rejection before any publish adapter is called.

Tests use small committed image fixtures and temporary package directories. They do not call the image MCP, browser MCPs, or live platforms.

## 15. Versioning and dependency record

This contract ships as `ai-hotspot-content-suite` v0.3.0 because it changes the package format and validation rules.

`upstreams.json` records:

- generic MCP repository URL;
- required semantic version `1.0.0`;
- audited commit SHA;
- license;
- purpose and local integration boundary.

The suite fails generation early when `provider_status.version` is incompatible. It may read newer patch versions after tests confirm compatibility; minor or major upgrades require an explicit dependency update.

## 16. Migration

Existing packages without `image-manifest.json` remain readable as historical artifacts but are not eligible for automated publication under v0.3.0.

Migration creates a manifest from deliberate editorial review, not by trusting old image-plan comments. Existing local images may be adopted only after signature, dimensions, bytes, hash, alt text, anchor, and platform order are recorded and validated.

## 17. Acceptance criteria

The v0.3.0 integration is ready when:

- a fresh package can move from planned images to verified local Markdown for all three platforms;
- all platform image-count and aspect-ratio rules are enforced;
- validators reject the known false positives: top-stacked plans, meaningless payloads, fenced-code plans, and unapproved image-free Toutiao packages;
- a package cannot publish with missing, extra, remote, reordered, stale, or hash-mismatched images;
- Humanizer and publish-body preparation preserve the image contract;
- tests pass without provider quota or live-platform access;
- documentation identifies `image-manifest.json` as canonical and the generic MCP as an independently versioned dependency.
