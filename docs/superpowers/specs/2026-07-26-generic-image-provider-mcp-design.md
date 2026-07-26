# Generic Image Provider MCP Design

**Date:** 2026-07-26

**Target release:** `generic-image-provider-mcp` v1.0.0

**Initial platform:** Windows

**Status:** Approved design; implementation plan: [Generic Image Provider MCP](../plans/2026-07-26-generic-image-provider-mcp.md)

## 1. Purpose

Build a provider-neutral MCP server that converts an explicit image request into a validated local image file. The server is a reusable infrastructure component: it knows how to call image providers and safely persist results, but it does not know how many images a Toutiao article needs or where a Xiaohongshu card belongs.

The server replaces the current prototype behavior that returns a temporary remote URL and permits broad local-file reads during editing.

## 2. Goals

- Expose stable generation, editing, capability-discovery, and optional HD-generation tools.
- Accept provider responses containing either a download URL or base64 image data.
- Save every successful result under an explicitly supplied, allowlisted directory.
- Reject overwrites, path traversal, UNC paths, drive escapes, and symlink escapes.
- Validate image content before making a result visible to callers.
- Return a local artifact contract that downstream workflows can verify by hash.
- Keep credentials, provider URLs, and generated media out of source control.
- Provide deterministic automated tests without consuming provider quota.

## 3. Non-goals

- Choosing article topics, visual themes, or platform-specific image counts.
- Editing Markdown or publishing content.
- Managing browser cookies or platform credentials.
- Supporting Linux or macOS in v1.0.0.
- Acting as a general file-reading or file-downloading service.
- Preserving a provider's remote URL as the final artifact.

## 4. Repository and release boundary

The MCP is maintained in a separate public repository named `generic-image-provider-mcp`. This keeps provider execution and security fixes independently releasable from `ai-hotspot-content-suite`.

The repository contains:

```text
generic-image-provider-mcp/
├── src/
│   ├── server.mjs
│   ├── config.mjs
│   ├── errors.mjs
│   ├── image-io.mjs
│   ├── path-policy.mjs
│   └── provider-client.mjs
├── test/
│   ├── fixtures/
│   ├── image-io.test.mjs
│   ├── path-policy.test.mjs
│   ├── provider-client.test.mjs
│   └── tools.test.mjs
├── scripts/
│   ├── install-windows.ps1
│   └── update-windows.ps1
├── .env.example
├── LICENSE
├── README.md
└── package.json
```

The first stable tag is `v1.0.0`. The content suite records the MCP repository URL, version, and Git commit SHA in `upstreams.json`.

## 5. Configuration

Configuration is read once during process startup. Invalid or missing security configuration prevents the server from starting.

| Variable | Required | Meaning |
|---|---:|---|
| `IMAGE_PROVIDER_ALLOWED_ROOTS` | Yes | Semicolon-separated absolute Windows directories under which output and reference files may reside |
| `IMAGE_PROVIDER_BASE_URL` | Yes | Provider API base URL |
| `IMAGE_PROVIDER_API_KEY` | Yes | Provider API credential |
| `IMAGE_PROVIDER_IMAGE_MODEL` | Yes | Standard generation model |
| `IMAGE_PROVIDER_EDIT_MODEL` | No | Editing model; absence disables `edit_image` |
| `IMAGE_PROVIDER_HD_MODEL` | No | HD model; absence disables `generate_hd_image` |
| `IMAGE_PROVIDER_TIMEOUT_MS` | No | Request timeout; default `120000`, allowed range `1000`–`300000` |
| `IMAGE_PROVIDER_MAX_RESPONSE_BYTES` | No | Maximum upstream image/download size; default `26214400` |
| `IMAGE_PROVIDER_MAX_REFERENCE_BYTES` | No | Maximum bytes per reference image; default `20971520` |
| `IMAGE_PROVIDER_MAX_REFERENCE_IMAGES` | No | Maximum reference-image count; default `4`, maximum `8` |

Allowed roots must be absolute local-drive paths. Empty roots, relative paths, filesystem roots such as `C:\`, and UNC/device paths are rejected. Roots are canonicalized and deduplicated at startup.

Logs may include provider hostname, model capability, latency, byte count, and stable error code. Logs must never include API keys, authorization headers, complete provider responses, base64 payloads, prompts by default, or private query strings.

## 6. MCP tool contract

### 6.1 `generate_image`

Creates one image with the standard model.

```json
{
  "prompt": "Editorial illustration of an AI model release",
  "output_dir": "C:\\Users\\NeoZeng\\Documents\\article-package\\images",
  "filename": "toutiao-body-01.png",
  "size": "1536x1024",
  "quality": "high"
}
```

Fields:

- `prompt`: required UTF-8 string, 1–8000 characters.
- `output_dir`: required absolute Windows directory inside an allowed root.
- `filename`: required basename with `.png`, `.jpg`, `.jpeg`, or `.webp`; directory separators are forbidden.
- `size`: required provider-supported `WIDTHxHEIGHT`; both dimensions must be 256–4096.
- `quality`: optional enum `standard` or `high`; default `standard`.

### 6.2 `edit_image`

Edits one or more local reference images. The tool is registered only when `IMAGE_PROVIDER_EDIT_MODEL` is configured. A stale cached invocation receives `CAPABILITY_UNAVAILABLE`.

```json
{
  "prompt": "Keep the composition and replace the blue background with warm gray",
  "reference_images": [
    "C:\\Users\\NeoZeng\\Documents\\article-package\\images\\source.png"
  ],
  "output_dir": "C:\\Users\\NeoZeng\\Documents\\article-package\\images",
  "filename": "source-edited.png",
  "size": "1536x1024",
  "quality": "high"
}
```

Each reference must:

- be an absolute local path within an allowed root;
- resolve to a regular file without escaping through a junction or symlink;
- pass file-signature validation as PNG, JPEG, or WebP;
- remain within the configured per-file and total-count limits.

The server sends only validated reference bytes to the configured provider. It never accepts a remote reference URL.

### 6.3 `generate_hd_image`

Uses the same input contract as `generate_image`, but calls `IMAGE_PROVIDER_HD_MODEL`. The tool is registered only when that model is configured. If a client invokes a stale cached tool definition, the server returns `CAPABILITY_UNAVAILABLE`.

### 6.4 `provider_status`

Returns configuration and capability state without exposing secrets or testing billable generation:

```json
{
  "ready": true,
  "capabilities": {
    "standard_generation": true,
    "editing": true,
    "hd_generation": false
  },
  "limits": {
    "max_response_bytes": 26214400,
    "max_reference_bytes": 20971520,
    "max_reference_images": 4,
    "timeout_ms": 120000
  },
  "allowed_root_count": 1,
  "version": "1.0.0"
}
```

`ready` means startup configuration is valid. It does not promise that the external provider is currently reachable.

## 7. Success result contract

Generation and editing return:

```json
{
  "path": "C:\\Users\\NeoZeng\\Documents\\article-package\\images\\toutiao-body-01.png",
  "mime_type": "image/png",
  "width": 1536,
  "height": 1024,
  "bytes": 1843250,
  "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "model": "configured-model-name",
  "capability": "standard_generation"
}
```

The absolute local `path` is the canonical artifact. A remote URL may be used internally during retrieval but is never returned as the content artifact.

## 8. Safe path and file lifecycle

For every output and reference path, the server:

1. Rejects NUL bytes, relative paths, wildcard characters, device names, UNC prefixes, and extended device prefixes.
2. Resolves the requested path against the real parent directory.
3. Verifies containment inside one configured root using Windows path semantics, not string-prefix comparison.
4. Rejects a parent junction or symlink that resolves outside its allowed root.
5. Rejects an output filename that already exists.

The output directory must already exist. The MCP does not recursively create caller-selected directories because directory provisioning belongs to the calling workflow.

Successful writes follow this sequence:

1. Stream provider bytes into a randomly named temporary file in the destination directory.
2. Enforce timeout and byte limits while streaming.
3. Validate magic bytes, decode dimensions, confirm supported format, and verify requested dimensions when the provider contract promises an exact size.
4. Compute SHA-256 from the final bytes.
5. Atomically rename the temporary file to the requested filename using a no-replace operation.
6. Return the success result.

Any failure closes streams and removes the temporary file. A concurrent file appearing at the final path is treated as `OUTPUT_EXISTS`; it is never overwritten.

## 9. Provider response handling

The provider adapter accepts only these response forms:

- one HTTPS image URL, downloaded with redirects disabled by default and a maximum of one same-host redirect when explicitly enabled;
- one base64 image payload in the provider's documented JSON field.

Downloads reject non-HTTPS URLs, loopback/link-local/private-network destinations unless the configured provider base itself is local, credential-bearing URLs, unsupported content types, partial responses, and oversized bodies. The downloaded bytes still undergo image-signature validation; response headers alone are insufficient.

The provider client owns vendor-specific request and response mapping. MCP tool handlers operate only on the provider-neutral contract.

## 10. Error contract

Errors use a stable code plus a redacted human-readable message:

| Code | Meaning |
|---|---|
| `INVALID_ARGUMENT` | A field is missing, malformed, or outside its allowed range |
| `PATH_NOT_ALLOWED` | Output or reference escapes the allowlist |
| `OUTPUT_EXISTS` | Final output filename already exists |
| `REFERENCE_INVALID` | Reference is missing, oversized, unsupported, or not an image |
| `CAPABILITY_UNAVAILABLE` | Requested model capability is not configured |
| `PROVIDER_AUTH_FAILED` | Provider rejected credentials |
| `PROVIDER_RATE_LIMITED` | Provider rejected the request due to quota or rate limit |
| `PROVIDER_TIMEOUT` | Provider or image download exceeded the configured timeout |
| `PROVIDER_BAD_RESPONSE` | Provider returned an unsupported or malformed response |
| `IMAGE_TOO_LARGE` | Response exceeded the configured byte limit |
| `IMAGE_INVALID` | Returned bytes are not a supported decodable image |
| `WRITE_FAILED` | Safe local persistence failed |
| `INTERNAL_ERROR` | Unexpected server failure with secrets redacted |

Provider HTTP status and a bounded, scrubbed summary may be attached to diagnostics. Raw authorization data and full response bodies are forbidden.

## 11. Test strategy

Tests use Node's built-in `node:test` runner and a local mock HTTP server. They never call a real image provider.

Required coverage:

- URL and base64 provider responses.
- PNG, JPEG, and WebP validation.
- Successful atomic persistence and correct dimensions, bytes, and SHA-256.
- Existing-file and concurrent-create overwrite rejection.
- Relative path, traversal, UNC, cross-drive, junction, and symlink escape rejection.
- Reference magic-byte, extension, size, count, and regular-file checks.
- Unsupported content type, malformed JSON, non-image body, oversized response, partial stream, redirect rejection, and timeout.
- Temporary-file cleanup after every failure class.
- API-key and authorization-header redaction.
- Separate standard, editing, and HD capability reporting.
- HD tool registration only when its model exists.

One real-provider smoke test may be run manually only after explicit user authorization because it can consume quota. It is excluded from the automated test suite.

## 12. Installation and update

`install-windows.ps1`:

- validates the installed Node.js version;
- installs production dependencies from the lockfile;
- places the server in a user-selected directory;
- prints a redacted Codex `config.toml` example;
- never creates or writes an API key.

`update-windows.ps1`:

- validates the requested release tag and repository origin;
- stages the new release beside the old installation;
- runs the full offline test suite;
- backs up the current server directory;
- switches the configured installation only after tests pass;
- preserves the previous version for rollback.

The repository includes `.env.example` with placeholder values only. `.gitignore` excludes `.env`, generated images, temporary files, logs, and local installation backups.

## 13. Acceptance criteria

The MCP is ready for v1.0.0 when:

- all required automated tests pass on a clean Windows checkout;
- no tool can read or write outside configured roots;
- existing files cannot be overwritten, including races;
- every successful call returns a validated local artifact and hash;
- provider credentials are absent from tests, logs, fixtures, Git history, and MCP results;
- README documents installation, configuration, capability discovery, security boundaries, and upgrade/rollback;
- the content suite can consume the result contract without provider-specific logic.
