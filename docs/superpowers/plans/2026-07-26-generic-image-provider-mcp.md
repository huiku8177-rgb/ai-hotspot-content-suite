# Generic Image Provider MCP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and release a Windows-first, provider-neutral MCP server that safely generates or edits one image into an allowlisted local path and returns verified artifact metadata.

**Architecture:** A thin JSON-RPC server delegates to focused configuration, path-policy, provider-client, image-format, and atomic-file modules. Provider responses may contain HTTPS URLs or base64 data, but successful MCP results contain only a validated local path and metadata. The project uses Node.js built-ins and `node:test`, so automated tests need neither provider credentials nor billable API calls.

**Tech Stack:** Node.js 22+, ECMAScript modules, built-in `fetch`, `node:test`, PowerShell 7, MCP JSON-RPC over stdio

## Global Constraints

- Implement in a separate repository named `generic-image-provider-mcp`; do not add runtime source to `ai-hotspot-content-suite`.
- Initial production support is Windows only and the first stable release is `v1.0.0`.
- Require `IMAGE_PROVIDER_ALLOWED_ROOTS`, `IMAGE_PROVIDER_BASE_URL`, `IMAGE_PROVIDER_API_KEY`, and `IMAGE_PROVIDER_IMAGE_MODEL`.
- Treat `IMAGE_PROVIDER_EDIT_MODEL` and `IMAGE_PROVIDER_HD_MODEL` as optional capabilities; register their tools only when configured.
- Default timeout is `120000` ms, maximum response is `26214400` bytes, maximum reference is `20971520` bytes, and maximum reference count is `4`.
- Output directories must already exist beneath an allowed root; never create caller-selected directories recursively.
- Reject relative, traversal, UNC, device, cross-drive, and symlink/junction escape paths.
- Never overwrite an existing output; use a temporary file plus atomic no-replace publication.
- Accept only PNG and JPEG bytes from either an HTTPS URL or base64 provider response. v1.0 only PNG/JPEG; WebP intentionally unsupported until trustworthy decoder.
- Never return a provider URL as the final artifact and never log credentials, authorization headers, base64 payloads, or complete provider responses.
- Automated tests must use a local mock server and must not consume provider quota.

---

## File map

| File | Responsibility |
|---|---|
| `package.json` | Node version, scripts, package metadata, and release version |
| `src/errors.mjs` | Stable public error codes and secret-safe error conversion |
| `src/config.mjs` | Parse and validate environment configuration once |
| `src/path-policy.mjs` | Canonical Windows allowlist, containment, reference, and output checks |
| `src/image-format.mjs` | Fully validate PNG/JPEG bytes, decode dimensions, and explicitly reject WebP |
| `src/image-io.mjs` | Bounded streaming, hashing, temporary-file cleanup, and no-replace publication |
| `src/provider-client.mjs` | Provider request mapping and URL/base64 response normalization |
| `src/tools.mjs` | MCP schemas, capability discovery, and provider-neutral tool handlers |
| `src/server.mjs` | Newline-delimited JSON-RPC stdio loop only |
| `test/fixtures.mjs` | Tiny valid PNG/JPEG fixtures plus a WebP rejection fixture |
| `test/*.test.mjs` | Offline unit and integration tests |
| `scripts/install-windows.ps1` | Safe first-time user installation |
| `scripts/update-windows.ps1` | Tested side-by-side update with backup |
| `.env.example` | Placeholder configuration names without secrets |
| `.gitignore` | Exclude secrets, artifacts, logs, temp files, and backups |
| `README.md` | Installation, tool contracts, security boundary, update, and rollback |

### Task 1: Repository scaffold, stable errors, and startup configuration

**Files:**

- Create: `package.json`
- Create: `src/errors.mjs`
- Create: `src/config.mjs`
- Create: `test/config.test.mjs`
- Create: `.gitignore`
- Create: `.env.example`

**Interfaces:**

- Produces: `McpError(code: string, message: string, cause?: unknown)`
- Produces: `toPublicError(error: unknown): { code: string, message: string }`
- Produces: `loadConfig(env: NodeJS.ProcessEnv): Readonly<ProviderConfig>`
- `ProviderConfig`: `{ allowedRoots: string[]; baseUrl: URL; apiKey: string; imageModel: string; editModel: string | null; hdModel: string | null; timeoutMs: number; maxResponseBytes: number; maxReferenceBytes: number; maxReferenceImages: number }`

- [ ] **Step 1: Create the package metadata**

```json
{
  "name": "generic-image-provider-mcp",
  "version": "1.0.0",
  "private": false,
  "type": "module",
  "engines": {
    "node": ">=22"
  },
  "scripts": {
    "start": "node src/server.mjs",
    "test": "node --test",
    "test:coverage": "node --test --experimental-test-coverage"
  },
  "license": "MIT"
}
```

- [ ] **Step 2: Write failing configuration tests**

```js
// test/config.test.mjs
import assert from "node:assert/strict";
import test from "node:test";
import { loadConfig } from "../src/config.mjs";

const validEnv = {
  IMAGE_PROVIDER_ALLOWED_ROOTS: String.raw`C:\work\images;D:\packages`,
  IMAGE_PROVIDER_BASE_URL: "https://provider.example/v1",
  IMAGE_PROVIDER_API_KEY: "secret-value",
  IMAGE_PROVIDER_IMAGE_MODEL: "image-standard"
};

test("loads exact defaults and optional capabilities", () => {
  const config = loadConfig(validEnv);
  assert.deepEqual(config.allowedRoots, [String.raw`C:\work\images`, String.raw`D:\packages`]);
  assert.equal(config.timeoutMs, 120000);
  assert.equal(config.maxResponseBytes, 26214400);
  assert.equal(config.maxReferenceBytes, 20971520);
  assert.equal(config.maxReferenceImages, 4);
  assert.equal(config.editModel, null);
  assert.equal(config.hdModel, null);
});

for (const root of ["C:\\", String.raw`\\server\share`, "relative"]) {
  test(`rejects unsafe allowed root: ${root}`, () => {
    assert.throws(
      () => loadConfig({ ...validEnv, IMAGE_PROVIDER_ALLOWED_ROOTS: root }),
      (error) => error.code === "INVALID_ARGUMENT"
    );
  });
}

test("redacts a credential accidentally included in a nested error", async () => {
  const { toPublicError } = await import("../src/errors.mjs");
  const result = toPublicError(new Error("Bearer secret-value"));
  assert.equal(result.code, "INTERNAL_ERROR");
  assert.equal(result.message.includes("secret-value"), false);
});
```

- [ ] **Step 3: Run the tests and verify the module is missing**

Run: `npm test -- test/config.test.mjs`

Expected: FAIL with `ERR_MODULE_NOT_FOUND` for `src/config.mjs`.

- [ ] **Step 4: Implement stable errors and strict configuration parsing**

```js
// src/errors.mjs
export class McpError extends Error {
  constructor(code, message, cause) {
    super(message, { cause });
    this.name = "McpError";
    this.code = code;
  }
}

export function toPublicError(error) {
  if (error instanceof McpError) return { code: error.code, message: error.message };
  return { code: "INTERNAL_ERROR", message: "Unexpected image-provider failure." };
}
```

```js
// src/config.mjs
import path from "node:path";
import { McpError } from "./errors.mjs";

const integer = (env, name, fallback, minimum, maximum) => {
  const raw = env[name]?.trim();
  const value = raw ? Number(raw) : fallback;
  if (!Number.isInteger(value) || value < minimum || value > maximum) {
    throw new McpError("INVALID_ARGUMENT", `${name} must be an integer from ${minimum} to ${maximum}.`);
  }
  return value;
};

const required = (env, name) => {
  const value = env[name]?.trim();
  if (!value) throw new McpError("INVALID_ARGUMENT", `${name} is required.`);
  return value;
};

const allowedRoots = (raw) => {
  const roots = [...new Set(raw.split(";").map((value) => path.win32.normalize(value.trim())).filter(Boolean))];
  for (const root of roots) {
    const parsed = path.win32.parse(root);
    if (!path.win32.isAbsolute(root) || root.startsWith("\\\\") || root.startsWith("\\\\?\\") || parsed.root === root) {
      throw new McpError("INVALID_ARGUMENT", "IMAGE_PROVIDER_ALLOWED_ROOTS must contain absolute local directories below a drive root.");
    }
  }
  if (!roots.length) throw new McpError("INVALID_ARGUMENT", "IMAGE_PROVIDER_ALLOWED_ROOTS is required.");
  return roots;
};

export function loadConfig(env = process.env) {
  const parsedUrl = new URL(required(env, "IMAGE_PROVIDER_BASE_URL"));
  if (!["https:", "http:"].includes(parsedUrl.protocol)) {
    throw new McpError("INVALID_ARGUMENT", "IMAGE_PROVIDER_BASE_URL must use HTTP or HTTPS.");
  }
  return Object.freeze({
    allowedRoots: allowedRoots(required(env, "IMAGE_PROVIDER_ALLOWED_ROOTS")),
    baseUrl: parsedUrl,
    apiKey: required(env, "IMAGE_PROVIDER_API_KEY"),
    imageModel: required(env, "IMAGE_PROVIDER_IMAGE_MODEL"),
    editModel: env.IMAGE_PROVIDER_EDIT_MODEL?.trim() || null,
    hdModel: env.IMAGE_PROVIDER_HD_MODEL?.trim() || null,
    timeoutMs: integer(env, "IMAGE_PROVIDER_TIMEOUT_MS", 120000, 1000, 300000),
    maxResponseBytes: integer(env, "IMAGE_PROVIDER_MAX_RESPONSE_BYTES", 26214400, 1024, 104857600),
    maxReferenceBytes: integer(env, "IMAGE_PROVIDER_MAX_REFERENCE_BYTES", 20971520, 1024, 52428800),
    maxReferenceImages: integer(env, "IMAGE_PROVIDER_MAX_REFERENCE_IMAGES", 4, 1, 8)
  });
}
```

- [ ] **Step 5: Add secret and artifact exclusions**

```gitignore
.env
*.log
*.tmp-*
generated/
backups/
node_modules/
coverage/
```

```dotenv
IMAGE_PROVIDER_ALLOWED_ROOTS=C:\image-provider-output
IMAGE_PROVIDER_BASE_URL=https://provider.example/v1
IMAGE_PROVIDER_API_KEY=
IMAGE_PROVIDER_IMAGE_MODEL=image-standard
IMAGE_PROVIDER_EDIT_MODEL=
IMAGE_PROVIDER_HD_MODEL=
IMAGE_PROVIDER_TIMEOUT_MS=120000
```

- [ ] **Step 6: Run the focused test**

Run: `npm test -- test/config.test.mjs`

Expected: PASS with five configuration tests and no credential in output.

- [ ] **Step 7: Commit**

```powershell
git add package.json src/errors.mjs src/config.mjs test/config.test.mjs .gitignore .env.example
git commit -m "feat: validate image provider configuration"
```

### Task 2: Windows allowlist and reference-file policy

**Files:**

- Create: `src/path-policy.mjs`
- Create: `test/path-policy.test.mjs`

**Interfaces:**

- Consumes: `ProviderConfig.allowedRoots`, `ProviderConfig.maxReferenceBytes`, `ProviderConfig.maxReferenceImages`
- Produces: `createPathPolicy(config): Promise<PathPolicy>`
- Produces: `PathPolicy.resolveOutput(outputDir: string, filename: string): Promise<string>`
- Produces: `PathPolicy.resolveReferences(paths: string[]): Promise<ReadonlyArray<{ path: string; bytes: Buffer }>>`

- [ ] **Step 1: Write failing containment tests**

```js
// test/path-policy.test.mjs
import assert from "node:assert/strict";
import { mkdtemp, mkdir, writeFile, symlink } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { createPathPolicy } from "../src/path-policy.mjs";

test("accepts a new basename below an allowed real directory", async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), "image-policy-"));
  const output = path.join(root, "out");
  await mkdir(output);
  const policy = await createPathPolicy({ allowedRoots: [root], maxReferenceBytes: 20, maxReferenceImages: 2 });
  assert.equal(await policy.resolveOutput(output, "cover.png"), path.join(output, "cover.png"));
});

for (const filename of ["..\\escape.png", "sub\\image.png", "CON.png", "same.png:stream"]) {
  test(`rejects unsafe filename ${filename}`, async () => {
    const root = await mkdtemp(path.join(os.tmpdir(), "image-policy-"));
    const policy = await createPathPolicy({ allowedRoots: [root], maxReferenceBytes: 20, maxReferenceImages: 2 });
    await assert.rejects(() => policy.resolveOutput(root, filename), (error) => error.code === "INVALID_ARGUMENT");
  });
}

test("rejects a junction escape", async (t) => {
  const root = await mkdtemp(path.join(os.tmpdir(), "image-policy-root-"));
  const outside = await mkdtemp(path.join(os.tmpdir(), "image-policy-outside-"));
  const link = path.join(root, "linked");
  try {
    await symlink(outside, link, "junction");
  } catch (error) {
    t.skip(`junction creation unavailable: ${error.code}`);
  }
  const policy = await createPathPolicy({ allowedRoots: [root], maxReferenceBytes: 20, maxReferenceImages: 2 });
  await assert.rejects(() => policy.resolveOutput(link, "escape.png"), (error) => error.code === "PATH_NOT_ALLOWED");
});

test("rejects oversized and non-regular references", async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), "image-policy-"));
  const file = path.join(root, "large.png");
  await writeFile(file, Buffer.alloc(21));
  const policy = await createPathPolicy({ allowedRoots: [root], maxReferenceBytes: 20, maxReferenceImages: 2 });
  await assert.rejects(() => policy.resolveReferences([file]), (error) => error.code === "REFERENCE_INVALID");
});
```

- [ ] **Step 2: Verify the policy test fails**

Run: `npm test -- test/path-policy.test.mjs`

Expected: FAIL with `ERR_MODULE_NOT_FOUND` for `src/path-policy.mjs`.

- [ ] **Step 3: Implement canonical containment and bounded reads**

```js
// src/path-policy.mjs
import { access, lstat, readFile, realpath } from "node:fs/promises";
import path from "node:path";
import { constants } from "node:fs";
import { McpError } from "./errors.mjs";

const deviceName = /^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)/i;
const inside = (root, candidate) => {
  const relative = path.win32.relative(root, candidate);
  return relative === "" || (!relative.startsWith(`..${path.win32.sep}`) && relative !== ".." && !path.win32.isAbsolute(relative));
};

export async function createPathPolicy(config) {
  const roots = await Promise.all(config.allowedRoots.map((root) => realpath(root)));

  const allowedRealPath = async (candidate) => {
    if (!path.win32.isAbsolute(candidate) || candidate.startsWith("\\\\") || candidate.startsWith("\\\\?\\")) {
      throw new McpError("PATH_NOT_ALLOWED", "Path must be an absolute local-drive path.");
    }
    const resolved = await realpath(candidate);
    if (!roots.some((root) => inside(root, resolved))) {
      throw new McpError("PATH_NOT_ALLOWED", "Path resolves outside configured roots.");
    }
    return resolved;
  };

  return Object.freeze({
    async resolveOutput(outputDir, filename) {
      if (path.win32.basename(filename) !== filename || deviceName.test(filename) || filename.includes(":")) {
        throw new McpError("INVALID_ARGUMENT", "filename must be one safe image basename.");
      }
      if (!/\.(png|jpe?g)$/i.test(filename)) {
        throw new McpError("INVALID_ARGUMENT", "filename must end in .png, .jpg, or .jpeg.");
      }
      const directory = await allowedRealPath(outputDir);
      const target = path.join(directory, filename);
      try {
        await access(target, constants.F_OK);
        throw new McpError("OUTPUT_EXISTS", "Output already exists.");
      } catch (error) {
        if (error instanceof McpError) throw error;
        if (error.code !== "ENOENT") throw new McpError("WRITE_FAILED", "Cannot inspect output path.", error);
      }
      return target;
    },

    async resolveReferences(referencePaths) {
      if (!Array.isArray(referencePaths) || referencePaths.length < 1 || referencePaths.length > config.maxReferenceImages) {
        throw new McpError("REFERENCE_INVALID", `reference_images must contain 1 to ${config.maxReferenceImages} paths.`);
      }
      return Promise.all(referencePaths.map(async (candidate) => {
        const resolved = await allowedRealPath(candidate);
        const stat = await lstat(resolved);
        if (!stat.isFile() || stat.size > config.maxReferenceBytes) {
          throw new McpError("REFERENCE_INVALID", "Reference must be a bounded regular file.");
        }
        return { path: resolved, bytes: await readFile(resolved) };
      }));
    }
  });
}
```

- [ ] **Step 4: Add explicit traversal, UNC, drive, count, missing-file, and in-root reference cases**

Extend the table in `test/path-policy.test.mjs` with these exact candidates:

```js
[
  String.raw`..\outside.png`,
  String.raw`\\server\share\outside.png`,
  String.raw`\\?\C:\outside.png`,
  String.raw`D:\outside.png`
]
```

Assert `PATH_NOT_ALLOWED`, and add one valid reference containing `Buffer.from("reference")` that returns the same bytes.

- [ ] **Step 5: Run the focused tests**

Run: `npm test -- test/path-policy.test.mjs`

Expected: PASS; the junction case may report SKIP only when Windows denies junction creation.

- [ ] **Step 6: Commit**

```powershell
git add src/path-policy.mjs test/path-policy.test.mjs
git commit -m "feat: enforce image path allowlist"
```

### Task 3: Image decoding, bounded provider responses, and atomic persistence

**Files:**

- Create: `src/image-format.mjs`
- Create: `src/image-io.mjs`
- Create: `src/provider-client.mjs`
- Create: `test/fixtures.mjs`
- Create: `test/image-io.test.mjs`
- Create: `test/provider-client.test.mjs`

**Interfaces:**

- Produces: `inspectImage(bytes: Buffer): { mimeType: "image/png" | "image/jpeg"; width: number; height: number }`
- Throws: stable `UNSUPPORTED_IMAGE` for any `RIFF....WEBP` input; persistence returns the same code for `.webp` targets.
- Produces: `persistImage({ bytes, targetPath, expectedSize, revalidateTarget }): Promise<ArtifactResult>`
- `revalidateTarget` is mandatory and must revalidate the resolved output immediately before temporary creation and immediately before no-replace publication.
- `ArtifactResult`: `{ path: string; mime_type: string; width: number; height: number; bytes: number; sha256: string }`
- Produces: `createProviderClient(config): { generate(input): Promise<Buffer>; edit(input): Promise<Buffer>; generateHd(input): Promise<Buffer> }`
- Internal: `requestJson(config, endpoint, payload): Promise<object>`
- Internal: `requestEditForm(config, input): Promise<object>`
- Internal: `requestHdJson(config, input): Promise<object>`
- Internal: `normalizeProviderResponse(config, payload): Promise<Buffer>`

- [ ] **Step 1: Add deterministic valid image fixtures**

Create `test/fixtures.mjs` exporting valid `png1x1` and `jpeg1x1` Buffers plus `webp1x1` solely as an unsupported-input regression fixture. Decode each from a fixed base64 literal checked into the test file.

- [ ] **Step 2: Write failing format and atomic-write tests**

```js
// test/image-io.test.mjs
import assert from "node:assert/strict";
import { mkdtemp, readFile, readdir, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { inspectImage } from "../src/image-format.mjs";
import { persistImage } from "../src/image-io.mjs";
import { png1x1, jpeg1x1, webp1x1 } from "./fixtures.mjs";

const revalidateTarget = async () => {};

for (const [name, bytes, mimeType] of [
  ["png", png1x1, "image/png"],
  ["jpeg", jpeg1x1, "image/jpeg"]
]) {
  test(`decodes ${name} dimensions`, () => {
    assert.deepEqual(inspectImage(bytes), { mimeType, width: 1, height: 1 });
  });
}

test("rejects WebP inspection as unsupported in v1.0", () => {
  assert.throws(() => inspectImage(webp1x1), (error) => error.code === "UNSUPPORTED_IMAGE");
});

test("publishes bytes without overwriting and returns the hash", async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), "image-write-"));
  const targetPath = path.join(root, "result.png");
  const result = await persistImage({ bytes: png1x1, targetPath, expectedSize: { width: 1, height: 1 }, revalidateTarget });
  assert.deepEqual(await readFile(targetPath), png1x1);
  assert.match(result.sha256, /^[0-9a-f]{64}$/);
  await assert.rejects(
    () => persistImage({ bytes: png1x1, targetPath, expectedSize: { width: 1, height: 1 }, revalidateTarget }),
    (error) => error.code === "OUTPUT_EXISTS"
  );
  assert.deepEqual((await readdir(root)).filter((name) => name.includes(".tmp-")), []);
});

test("removes the temporary file after dimension mismatch", async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), "image-write-"));
  await assert.rejects(
    () => persistImage({
      bytes: png1x1,
      targetPath: path.join(root, "bad.png"),
      expectedSize: { width: 2, height: 2 },
      revalidateTarget
    }),
    (error) => error.code === "IMAGE_INVALID"
  );
  assert.deepEqual(await readdir(root), []);
});
```

- [ ] **Step 3: Run the image I/O tests and verify failure**

Run: `npm test -- test/image-io.test.mjs`

Expected: FAIL with missing `src/image-format.mjs`.

- [ ] **Step 4: Implement exact format parsing and no-replace persistence**

In `src/image-format.mjs`:

- PNG: require the 8-byte PNG signature, `IHDR` at byte 12, and read big-endian width/height at bytes 16/20.
- JPEG: require `FF D8`, validate marker segments and entropy data, and read dimensions only from SOF0/SOF1/SOF2 markers. Track the frame components completed by legal SOS segments and reject EOI until every frame component is covered.
- WebP: do not parse VP8, VP8L, or VP8X with header-only heuristics. Reject every `RIFF....WEBP` input and `.webp` persistence target with stable `UNSUPPORTED_IMAGE`.
- Reject zero, negative, truncated, over-4096, or structurally invalid PNG/JPEG images with `IMAGE_INVALID`.
- Require the output extension to agree with the decoded MIME type; `.jpg` and `.jpeg` both map to `image/jpeg`.

```js
// src/image-io.mjs
import { createHash, randomUUID } from "node:crypto";
import { link, unlink, writeFile } from "node:fs/promises";
import path from "node:path";
import { McpError } from "./errors.mjs";
import { inspectImage } from "./image-format.mjs";

export async function persistImage({ bytes, targetPath, expectedSize, revalidateTarget }) {
  if (typeof revalidateTarget !== "function") {
    throw new McpError("INVALID_ARGUMENT", "A target revalidation callback is required.");
  }
  const temporaryPath = path.join(path.dirname(targetPath), `.${path.basename(targetPath)}.tmp-${randomUUID()}`);
  try {
    await revalidateTarget();
    await writeFile(temporaryPath, bytes, { flag: "wx" });
    const image = inspectImage(bytes);
    if (image.width !== expectedSize.width || image.height !== expectedSize.height) {
      throw new McpError("IMAGE_INVALID", "Returned dimensions do not match the requested size.");
    }
    await revalidateTarget();
    try {
      await link(temporaryPath, targetPath);
    } catch (error) {
      if (error.code === "EEXIST") throw new McpError("OUTPUT_EXISTS", "Output already exists.", error);
      throw new McpError("WRITE_FAILED", "Could not publish the output atomically.", error);
    }
    await unlink(temporaryPath);
    return {
      path: targetPath,
      mime_type: image.mimeType,
      width: image.width,
      height: image.height,
      bytes: bytes.length,
      sha256: createHash("sha256").update(bytes).digest("hex")
    };
  } catch (error) {
    await unlink(temporaryPath).catch(() => undefined);
    throw error;
  }
}
```

- [ ] **Step 5: Write failing provider response tests with a local HTTP server**

```js
// test/provider-client.test.mjs
import assert from "node:assert/strict";
import http from "node:http";
import test from "node:test";
import { createProviderClient } from "../src/provider-client.mjs";
import { png1x1 } from "./fixtures.mjs";

test("normalizes base64 and same-host HTTPS image responses", async (t) => {
  const server = http.createServer((request, response) => {
    if (request.url === "/v1/images/generations") {
      response.setHeader("content-type", "application/json");
      response.end(JSON.stringify({ data: [{ b64_json: png1x1.toString("base64") }] }));
      return;
    }
    response.statusCode = 404;
    response.end();
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  const { port } = server.address();
  const client = createProviderClient({
    baseUrl: new URL(`http://127.0.0.1:${port}/v1`),
    apiKey: "test-key",
    imageModel: "test-model",
    editModel: null,
    hdModel: null,
    timeoutMs: 1000,
    maxResponseBytes: 1024
  });
  assert.deepEqual(await client.generate({ prompt: "test", size: "1x1", quality: "standard" }), png1x1);
});

test("rejects an oversized base64 response", async (t) => {
  const server = http.createServer((request, response) => {
    response.setHeader("content-type", "application/json");
    response.end(JSON.stringify({ data: [{ b64_json: Buffer.alloc(1025).toString("base64") }] }));
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  const { port } = server.address();
  const client = createProviderClient({
    baseUrl: new URL(`http://127.0.0.1:${port}/v1`),
    apiKey: "test-key",
    imageModel: "test-model",
    editModel: null,
    hdModel: null,
    timeoutMs: 1000,
    maxResponseBytes: 1024
  });
  await assert.rejects(
    () => client.generate({ prompt: "test", size: "1x1", quality: "standard" }),
    (error) => error.code === "IMAGE_TOO_LARGE"
  );
});
```

- [ ] **Step 6: Implement provider requests and bounded URL/base64 extraction**

`src/provider-client.mjs` must:

- POST generation JSON to `/images/generations`;
- POST editing `FormData` to `/images/edits`;
- POST HD chat JSON to `/chat/completions`;
- request one result with `response_format: "b64_json"` where supported;
- accept `data[0].b64_json`, `data[0].url`, or one image URL in chat content;
- abort after `timeoutMs`;
- limit decoded and streamed bytes to `maxResponseBytes`;
- disable redirects, except one same-host HTTPS redirect;
- reject credential-bearing, non-HTTPS, private-network download URLs unless the configured base URL itself is loopback;
- map 401/403 to `PROVIDER_AUTH_FAILED`, 429 to `PROVIDER_RATE_LIMITED`, aborts to `PROVIDER_TIMEOUT`, and malformed payloads to `PROVIDER_BAD_RESPONSE`.
- call `inspectImage` on normalized bytes before returning them so non-image provider payloads fail with `IMAGE_INVALID`.

The public constructor and generation shape are:

```js
async function requestGeneratedBytes(config, endpoint, payload) {
  return normalizeProviderResponse(config, await requestJson(config, endpoint, payload));
}

async function requestEditedBytes(config, input) {
  if (!config.editModel) throw new McpError("CAPABILITY_UNAVAILABLE", "Editing is not configured.");
  return normalizeProviderResponse(config, await requestEditForm(config, input));
}

async function requestHdBytes(config, input) {
  if (!config.hdModel) throw new McpError("CAPABILITY_UNAVAILABLE", "HD generation is not configured.");
  return normalizeProviderResponse(config, await requestHdJson(config, input));
}

export function createProviderClient(config) {
  return Object.freeze({
    generate: (input) => requestGeneratedBytes(config, "/images/generations", {
      model: config.imageModel,
      prompt: input.prompt,
      n: 1,
      size: input.size,
      quality: input.quality,
      response_format: "b64_json"
    }),
    edit: (input) => requestEditedBytes(config, input),
    generateHd: (input) => requestHdBytes(config, input)
  });
}
```

- [ ] **Step 7: Add timeout, partial-stream, redirect, non-image, malformed JSON, and key-redaction cases**

Use one table-driven local mock server. Assert the stable codes:

```js
[
  ["/timeout", "PROVIDER_TIMEOUT"],
  ["/partial", "PROVIDER_BAD_RESPONSE"],
  ["/redirect-cross-host", "PROVIDER_BAD_RESPONSE"],
  ["/not-image", "IMAGE_INVALID"],
  ["/malformed-json", "PROVIDER_BAD_RESPONSE"],
  ["/rate-limit", "PROVIDER_RATE_LIMITED"]
]
```

Capture thrown messages and test output and assert neither contains `test-key`.

- [ ] **Step 8: Run focused tests**

Run: `npm test -- test/image-io.test.mjs test/provider-client.test.mjs`

Expected: PASS with all mock-server cases and no remaining `.tmp-` files.

- [ ] **Step 9: Commit**

```powershell
git add src/image-format.mjs src/image-io.mjs src/provider-client.mjs test/fixtures.mjs test/image-io.test.mjs test/provider-client.test.mjs
git commit -m "feat: persist validated provider images"
```

### Task 4: MCP tools, capability discovery, and stdio server

**Files:**

- Create: `src/tools.mjs`
- Create: `src/server.mjs`
- Create: `test/tools.test.mjs`
- Create: `test/server.test.mjs`

**Interfaces:**

- Consumes: `loadConfig`, `createPathPolicy`, `createProviderClient`, `persistImage`
- Produces: `createToolService({ config, paths, provider }): { listTools(): ToolSchema[]; callTool(name: string, args: unknown): Promise<McpContentResult> }`
- Produces: `handleRpc(service, message): Promise<JsonRpcResponse | null>`
- MCP tool names: `generate_image`, `edit_image`, `generate_hd_image`, `provider_status`

- [ ] **Step 1: Write failing capability and result-contract tests**

```js
// test/tools.test.mjs
import assert from "node:assert/strict";
import test from "node:test";
import { createToolService } from "../src/tools.mjs";

const artifact = {
  path: String.raw`C:\allowed\result.png`,
  mime_type: "image/png",
  width: 1536,
  height: 1024,
  bytes: 42,
  sha256: "a".repeat(64)
};

function makeServiceReturning(result) {
  return createToolService({
    config: {
      allowedRoots: [String.raw`C:\allowed`],
      imageModel: "standard",
      editModel: null,
      hdModel: null,
      timeoutMs: 120000,
      maxResponseBytes: 26214400,
      maxReferenceBytes: 20971520,
      maxReferenceImages: 4
    },
    paths: {
      resolveOutput: async () => String.raw`C:\allowed\result.png`,
      revalidateOutput: async () => undefined,
      resolveReferences: async () => []
    },
    provider: {
      generate: async () => Buffer.from("provider-bytes")
    },
    persist: async ({ revalidateTarget }) => {
      await revalidateTarget();
      return result;
    }
  });
}

test("lists optional tools only when configured", () => {
  const service = createToolService({
    config: { editModel: null, hdModel: null, imageModel: "standard", timeoutMs: 120000, maxResponseBytes: 26214400, maxReferenceBytes: 20971520, maxReferenceImages: 4, allowedRoots: ["C:\\allowed"] },
    paths: {},
    provider: {}
  });
  assert.deepEqual(service.listTools().map((tool) => tool.name), ["generate_image", "provider_status"]);
});

test("returns the local artifact and never a provider URL", async () => {
  const service = makeServiceReturning(artifact);
  const result = await service.callTool("generate_image", {
    prompt: "Editorial AI illustration",
    output_dir: String.raw`C:\allowed`,
    filename: "result.png",
    size: "1536x1024",
    quality: "high"
  });
  assert.deepEqual(JSON.parse(result.content[0].text), { ...artifact, model: "standard", capability: "standard_generation" });
  assert.equal(result.content[0].text.includes("https://"), false);
});
```

- [ ] **Step 2: Verify the tool test fails**

Run: `npm test -- test/tools.test.mjs`

Expected: FAIL with `ERR_MODULE_NOT_FOUND` for `src/tools.mjs`.

- [ ] **Step 3: Implement exact schemas and orchestration**

Every persistence call must pass `revalidateTarget: () => paths.revalidateOutput(targetPath)`. Omitting this callback or replacing it with a no-op is a release-blocking error.

Each generation schema requires `prompt`, `output_dir`, `filename`, and `size`; `quality` is `standard` or `high`. Validate prompt length 1–8000, basename extension, and dimensions 256–4096 before calling the provider.

```js
const parseSize = (value) => {
  const match = /^(\d{3,4})x(\d{3,4})$/.exec(value);
  if (!match) throw new McpError("INVALID_ARGUMENT", "size must use WIDTHxHEIGHT.");
  const width = Number(match[1]);
  const height = Number(match[2]);
  if (width < 256 || width > 4096 || height < 256 || height > 4096) {
    throw new McpError("INVALID_ARGUMENT", "size dimensions must be from 256 to 4096.");
  }
  return { width, height };
};

const textResult = (value) => ({ content: [{ type: "text", text: JSON.stringify(value) }] });

const capabilityFor = (name) => ({
  generate_image: "standard_generation",
  edit_image: "editing",
  generate_hd_image: "hd_generation"
})[name];

const modelFor = (name, config) => ({
  generate_image: config.imageModel,
  edit_image: config.editModel,
  generate_hd_image: config.hdModel
})[name];

const providerStatus = (config) => ({
  ready: true,
  capabilities: {
    standard_generation: true,
    editing: Boolean(config.editModel),
    hd_generation: Boolean(config.hdModel)
  },
  limits: {
    max_response_bytes: config.maxResponseBytes,
    max_reference_bytes: config.maxReferenceBytes,
    max_reference_images: config.maxReferenceImages,
    timeout_ms: config.timeoutMs
  },
  allowed_root_count: config.allowedRoots.length,
  version: "1.0.0"
});

const schema = (name, required, properties) => ({
  name,
  description: `${name.replaceAll("_", " ")} through the configured provider.`,
  inputSchema: { type: "object", additionalProperties: false, required, properties }
});

const commonProperties = {
  prompt: { type: "string", minLength: 1, maxLength: 8000 },
  output_dir: { type: "string", minLength: 3 },
  filename: { type: "string", pattern: "^[^\\\\/:*?\"<>|]+\\.(png|jpe?g)$" },
  size: { type: "string", pattern: "^[0-9]{3,4}x[0-9]{3,4}$" },
  quality: { type: "string", enum: ["standard", "high"], default: "standard" }
};

const generationTool = schema("generate_image", ["prompt", "output_dir", "filename", "size"], commonProperties);
const hdTool = schema("generate_hd_image", ["prompt", "output_dir", "filename", "size"], commonProperties);
const editingTool = schema(
  "edit_image",
  ["prompt", "reference_images", "output_dir", "filename", "size"],
  { ...commonProperties, reference_images: { type: "array", minItems: 1, maxItems: 8, items: { type: "string" } } }
);
const statusTool = schema("provider_status", [], {});

const validateToolInput = (name, value) => {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new McpError("INVALID_ARGUMENT", "Tool arguments must be one object.");
  }
  if (!["generate_image", "edit_image", "generate_hd_image"].includes(name)) {
    throw new McpError("INVALID_ARGUMENT", "Unknown image-provider tool.");
  }
  for (const key of ["prompt", "output_dir", "filename", "size"]) {
    if (typeof value[key] !== "string" || !value[key].trim()) {
      throw new McpError("INVALID_ARGUMENT", `${key} is required.`);
    }
  }
  if (value.prompt.length > 8000) throw new McpError("INVALID_ARGUMENT", "prompt is too long.");
  if (!/^[^\\/:*?"<>|]+\.(png|jpe?g)$/i.test(value.filename)) {
    throw new McpError("INVALID_ARGUMENT", "filename must end in .png, .jpg, or .jpeg.");
  }
  parseSize(value.size);
  if (name === "edit_image" && (!Array.isArray(value.reference_images) || !value.reference_images.length)) {
    throw new McpError("INVALID_ARGUMENT", "reference_images is required.");
  }
  return { ...value, quality: value.quality ?? "standard" };
};

export function createToolService({ config, paths, provider, persist = persistImage }) {
  const tools = [generationTool, ...(config.editModel ? [editingTool] : []), ...(config.hdModel ? [hdTool] : []), statusTool];
  return Object.freeze({
    listTools: () => tools,
    async callTool(name, rawArgs) {
      if (name === "provider_status") return textResult(providerStatus(config));
      const input = validateToolInput(name, rawArgs);
      const targetPath = await paths.resolveOutput(input.output_dir, input.filename);
      const references = name === "edit_image" ? await paths.resolveReferences(input.reference_images) : [];
      const bytes = name === "generate_image"
        ? await provider.generate(input)
        : name === "edit_image"
          ? await provider.edit({ ...input, references })
          : await provider.generateHd(input);
      const artifact = await persist({
        bytes,
        targetPath,
        expectedSize: parseSize(input.size),
        revalidateTarget: () => paths.revalidateOutput(targetPath)
      });
      return textResult({
        ...artifact,
        model: modelFor(name, config),
        capability: capabilityFor(name)
      });
    }
  });
}
```

`provider_status` returns booleans for `standard_generation`, `editing`, and `hd_generation`, all four configured limits, `allowed_root_count`, and version `1.0.0`.

- [ ] **Step 4: Write failing newline-delimited JSON-RPC tests**

```js
// test/server.test.mjs
import assert from "node:assert/strict";
import test from "node:test";
import { handleRpc } from "../src/server.mjs";

test("handles initialize and tools/list", async () => {
  const service = { listTools: () => [{ name: "provider_status", inputSchema: { type: "object" } }] };
  const initialized = await handleRpc(service, { jsonrpc: "2.0", id: 1, method: "initialize" });
  assert.equal(initialized.result.serverInfo.version, "1.0.0");
  const listed = await handleRpc(service, { jsonrpc: "2.0", id: 2, method: "tools/list" });
  assert.equal(listed.result.tools[0].name, "provider_status");
});

test("returns a redacted stable tool error", async () => {
  const service = { callTool: async () => { throw new Error("Bearer secret-value"); } };
  const response = await handleRpc(service, { jsonrpc: "2.0", id: 3, method: "tools/call", params: { name: "generate_image", arguments: {} } });
  assert.equal(response.error.data.code, "INTERNAL_ERROR");
  assert.equal(JSON.stringify(response).includes("secret-value"), false);
});
```

- [ ] **Step 5: Implement the stdio boundary**

`src/server.mjs` exports `handleRpc` without starting stdio during import. Start the readline loop only when `import.meta.url === pathToFileURL(process.argv[1]).href`.

```js
const success = (id, result) => ({ jsonrpc: "2.0", id, result });
const rpcError = (id, code, message, publicCode) => ({
  jsonrpc: "2.0",
  id,
  error: { code, message, data: { code: publicCode } }
});

export async function handleRpc(service, message) {
  try {
    if (message.method === "initialize") {
      return success(message.id, { protocolVersion: "2024-11-05", capabilities: { tools: {} }, serverInfo: { name: "generic-image-provider", version: "1.0.0" } });
    }
    if (message.method === "tools/list") return success(message.id, { tools: service.listTools() });
    if (message.method === "tools/call") return success(message.id, await service.callTool(message.params?.name, message.params?.arguments ?? {}));
    if (message.id === undefined) return null;
    return rpcError(message.id, -32601, "Method not found.", "INVALID_ARGUMENT");
  } catch (error) {
    const publicError = toPublicError(error);
    return rpcError(message.id, -32603, publicError.message, publicError.code);
  }
}
```

At process startup, call `loadConfig`, `createPathPolicy`, `createProviderClient`, and `createToolService` once. Send logs to stderr only; stdout contains JSON-RPC responses only.

- [ ] **Step 6: Run all server and tool tests**

Run: `npm test -- test/tools.test.mjs test/server.test.mjs`

Expected: PASS, with optional tools absent when their model is absent and present when configured.

- [ ] **Step 7: Commit**

```powershell
git add src/tools.mjs src/server.mjs test/tools.test.mjs test/server.test.mjs
git commit -m "feat: expose safe image MCP tools"
```

### Task 5: Windows installation, update, documentation, and release gate

**Files:**

- Create: `scripts/install-windows.ps1`
- Create: `scripts/update-windows.ps1`
- Create: `test/install-scripts.test.mjs`
- Create: `README.md`
- Create: `LICENSE`

**Interfaces:**

- Consumes: a checked-out release and a user-selected installation directory
- Produces: a tested installation directory plus a redacted `config.toml` example
- Produces: a side-by-side update with a retained rollback directory

- [ ] **Step 1: Write failing script-contract tests**

```js
// test/install-scripts.test.mjs
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

test("installation scripts never write credential values", async () => {
  const install = await readFile(new URL("../scripts/install-windows.ps1", import.meta.url), "utf8");
  const update = await readFile(new URL("../scripts/update-windows.ps1", import.meta.url), "utf8");
  assert.match(install, /param\(/);
  assert.match(install, /IMAGE_PROVIDER_API_KEY/);
  assert.doesNotMatch(install + update, /gho_|sk-proj-|Bearer\s+[A-Za-z0-9]/);
});

test("update runs tests before switching installations", async () => {
  const update = await readFile(new URL("../scripts/update-windows.ps1", import.meta.url), "utf8");
  assert.ok(update.indexOf("npm test") < update.indexOf("Move-Item"));
  assert.match(update, /backup/i);
});
```

- [ ] **Step 2: Run the script tests and verify missing files**

Run: `npm test -- test/install-scripts.test.mjs`

Expected: FAIL with `ENOENT` for `scripts/install-windows.ps1`.

- [ ] **Step 3: Implement safe PowerShell installation**

`install-windows.ps1` parameters:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$InstallDirectory
)
```

Resolve and verify `$InstallDirectory`, reject drive roots, require Node 22+, run `npm ci --omit=dev`, copy only tracked release files, run `npm test`, and print a `config.toml` block containing environment-variable names but no values. Use `-LiteralPath` for every filesystem operation.

- [ ] **Step 4: Implement tested side-by-side update**

`update-windows.ps1` parameters:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$CurrentDirectory,
    [Parameter(Mandatory = $true)]
    [string]$ReleaseDirectory
)
```

Resolve both directories, verify neither is a drive root, verify repository origin and requested tag, stage into a sibling directory, run `npm ci` and `npm test`, rename the current installation to a timestamped `backup-*` sibling, and rename the staged release to the original installation name. If the final rename fails, restore the backup before returning a nonzero exit code.

- [ ] **Step 5: Document exact usage and security boundaries**

README sections:

```markdown
## Tools
## Windows installation
## Codex configuration
## Allowed roots
## Provider compatibility
## Offline tests
## Manual smoke test
## Update and rollback
## Threat model
```

Document all environment variables, input/result JSON, supported formats, no-overwrite behavior, optional tool discovery, stable error codes, and the rule that a real-provider smoke test requires explicit quota authorization. The supported-formats section must say exactly: “v1.0 only PNG/JPEG; WebP intentionally unsupported until trustworthy decoder”.

The `## Threat model` acceptance criteria must state all of the following:

- Output revalidation is mandatory and executes twice: immediately before temporary creation and immediately before the final no-replace link.
- With Node built-in Windows filesystem APIs, an instruction-level namespace race remains between the final revalidation and the no-replace link only when an attacker already has same-account permission to rewrite the configured output-tree namespace.
- This residual same-account race is an accepted threat-model limitation; it does not permit omitting either revalidation and does not expand trust to other local users.

- [ ] **Step 6: Run the complete offline suite and inspect coverage**

Run: `npm test`

Expected: PASS with no network access beyond loopback mock servers.

Run: `npm run test:coverage`

Expected: PASS; configuration, path policy, provider mapping, image parsing, atomic cleanup, tools, and RPC handlers all appear in the coverage report.

- [ ] **Step 7: Scan the repository for accidental secrets and generated media**

Run:

```powershell
rg -n "gho_|sk-proj-|Authorization:\s*Bearer|IMAGE_PROVIDER_API_KEY=.+" .
git status --short
```

Expected: only the intentional redaction test pattern and placeholder `.env.example` line are reported; no `.env`, output image, temp file, log, or backup is tracked.

- [ ] **Step 8: Commit**

```powershell
git add scripts/install-windows.ps1 scripts/update-windows.ps1 test/install-scripts.test.mjs README.md LICENSE
git commit -m "docs: package image MCP for Windows"
```

### Task 6: GitHub publication and local migration

**Files:**

- Modify locally only: `C:\Users\NeoZeng\.codex\config.toml`
- Replace locally only after backup: `C:\Users\NeoZeng\.codex\mcp-servers\image-provider`
- No credential-bearing file is committed

**Interfaces:**

- Consumes: tested commit on `main`
- Produces: public repository `https://github.com/huiku8177-rgb/generic-image-provider-mcp`
- Produces: tag and GitHub release `v1.0.0`
- Produces: local `provider_status.version === "1.0.0"`

- [ ] **Step 1: Create the public repository from the tested local checkout**

Run:

```powershell
gh repo create huiku8177-rgb/generic-image-provider-mcp --public --source . --remote origin --push
```

Expected: the repository URL is returned and `git status --short` remains empty.

- [ ] **Step 2: Create the stable tag only after CI passes**

Run:

```powershell
git tag -a v1.0.0 -m "generic-image-provider-mcp v1.0.0"
git push origin v1.0.0
gh release create v1.0.0 --generate-notes
```

Expected: GitHub shows a public `v1.0.0` release attached to the tested commit.

- [ ] **Step 3: Back up and install the local server**

From the checked-out v1.0.0 release directory, run:

```powershell
$releaseDirectory = (Resolve-Path '.').Path
& .\scripts\update-windows.ps1 `
-CurrentDirectory 'C:\Users\NeoZeng\.codex\mcp-servers\image-provider' `
-ReleaseDirectory $releaseDirectory
```

The script, not a manual recursive delete, creates the rollback directory.

- [ ] **Step 4: Update only the command and args in Codex configuration**

Preserve the existing provider environment values. Point `mcp_servers.image_provider.command` to the verified Node 22+ executable and `args` to the installed `src/server.mjs`. Add `IMAGE_PROVIDER_ALLOWED_ROOTS` through the existing secure environment mechanism; do not paste `IMAGE_PROVIDER_API_KEY` into Git, chat, or test output.

- [ ] **Step 5: Restart Codex and run a non-billable status check**

Call `provider_status`.

Expected:

```json
{
  "ready": true,
  "capabilities": {
    "standard_generation": true,
    "editing": true,
    "hd_generation": false
  },
  "version": "1.0.0"
}
```

The editing and HD booleans must reflect the actual local environment rather than the illustrative values above.

- [ ] **Step 6: Run one billable smoke test only with explicit user authorization**

Generate one 256×256 image into a disposable allowlisted directory, verify the returned path, image signature, dimensions, bytes, and SHA-256, and keep the output outside Git. If authorization is not given, record the smoke test as `not_run_quota_authorization_missing`; this does not invalidate the offline release gate.
