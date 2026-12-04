# Plan: Kilo harness compatibility for this repo

## Goal
Make Kilo Code reuse this repo's existing Claude/opencode harness with minimal, DRY additions:
1. A `kilo.json` that loads the existing `.claude/rules/*.md` and `.claude/skills/*/SKILL.md`.
2. Four thin Kilo plugins under `.kilo/plugin/` that re-export the **existing named plugin functions** in `.opencode/plugins/*.js`, restoring the four guardrails Kilo cannot get from Claude hooks.

Out of scope: model/provider selection, removing or rewriting `.claude/hooks` or `.opencode/plugins` default exports, changing app code.

## Why this shape (verified)
- Kilo is an opencode fork. Plugin contract (kilo.ai/docs/automate/extending/plugins + `@kilocode/plugin`):
  - Load dir: `.kilo/plugin/*.{ts,js}` (auto-discovered; legacy `.kilocode/`).
  - Default export: `{ id, server: Plugin }` where `Plugin = async () => Hooks`.
  - `tool.execute.before`: `(input: {tool, sessionID, callID}, output: {args}) => Promise<void>`; `input.tool === "bash"`; mutate `output.args.command`; **throwing an Error blocks the call** (matches the `env-guard` doc example).
- The named exports `DbMutationPlugin`, `DockerBuildPlugin`, `DocsSyncPlugin`, `TestEnforcePlugin` in `.opencode/plugins/*.js` are **already exactly this `Plugin` shape** (`async () => ({ "tool.execute.before": (input, output) => ... })` with `input.tool`/`output.args`). The opencode *default* exports use a different older API (`ctx.tool.hook`, `event.tool === "shell"`) — those stay for opencode and are not reused.
- Transitive imports are safe: only `test-enforce.js` imports `../lib/*.js`, resolved relative to `.opencode/plugins/` → `.opencode/lib/`, independent of who imports the file.
- No double-firing: Claude Code runs `.claude/hooks`, opencode runs `.opencode/plugins` default exports, Kilo runs `.kilo/plugin` — disjoint.

## Decisions (settled)
- Config file: repo-root `kilo.json` (next to `AGENTS.md`; both `./kilo.json` and `.kilo/kilo.json` load, root is more discoverable).
- Wrapper language: plain `.js` (avoids TS type friction importing untyped `.js`; bun loads `.js` from `.kilo/plugin/` fine).
- Reuse over reimplement: wrappers import the named exports from `.opencode/plugins/` so there is a single source of truth (no logic duplication/drift).

## Tasks (ordered)

1. **Create `kilo.json`** at repo root:
   ```jsonc
   {
     "$schema": "https://app.kilo.ai/config.json",
     "instructions": [".claude/rules/*.md"],
     "skills": { "paths": ["./.claude/skills"] }
   }
   ```
   - `instructions` pulls the 6 rule files (Kilo does not read `.opencode/opencode.json`, so this must be repeated here).
   - `skills.paths` points at the existing `.claude/skills` root; layout `skills/<name>/SKILL.md` + `name`/`description` frontmatter already matches Kilo's skill discovery.
   - Plugins are auto-discovered from `.kilo/plugin/`; no `plugin` array needed. (Fallback: add `"plugin": ["./.kilo/plugin/<name>.js", ...]` only if discovery does not pick them up.)

2. **Create `.kilo/plugin/db-mutation.js`**:
   ```js
   import { DbMutationPlugin } from "../../.opencode/plugins/db-mutation.js"
   export default { id: "db-mutation", server: DbMutationPlugin }
   ```

3. **Create `.kilo/plugin/docker-build.js`**:
   ```js
   import { DockerBuildPlugin } from "../../.opencode/plugins/docker-build.js"
   export default { id: "docker-build", server: DockerBuildPlugin }
   ```

4. **Create `.kilo/plugin/docs-sync.js`**:
   ```js
   import { DocsSyncPlugin } from "../../.opencode/plugins/docs-sync.js"
   export default { id: "docs-sync", server: DocsSyncPlugin }
   ```

5. **Create `.kilo/plugin/test-enforce.js`**:
   ```js
   import { TestEnforcePlugin } from "../../.opencode/plugins/test-enforce.js"
   export default { id: "test-enforce", server: TestEnforcePlugin }
   ```

6. **Validate** (read-only / non-mutating only):
   - `kilo plugin` (or start `kilo`) → confirm the four plugins load with no import/resolve errors; check `--log-level DEBUG` if a plugin is missing.
   - In a Kilo session, run a harmless mutating-looking command, e.g. `mysql jobs -e "select 1"` without the token → must be **blocked** with the db-mutation message; re-run with `AI_DB_WRITE_APPROVED` appended → allowed.
   - Run `./scripts/test.sh web` after an `apps/web/src/**` edit → confirm `commonlib` is injected and the `[test-enforce]` reminder appears.
   - `docker compose up` (no `--build`) → confirm `--build` is injected; `docker compose logs` → unchanged.
   - Edit `docker-compose.yml` → confirm the `[docs-sync]` reminder fires once.
   - Confirm `.claude/skills` skills appear in Kilo's `/skills` (or skill menu) and `.claude/rules/*.md` are in the system prompt.

## Risks / notes
- **Instruction duplication**: Kilo auto-loads both `AGENTS.md` and `.claude/CLAUDE.md` (near-identical here) → duplicated context. Pre-existing; not blocking. Mitigate later by trimming one, if desired.
- **Cross-dir import**: wrappers import from `.opencode/`. If a future change moves/renames `.opencode/plugins`, wrappers break. Acceptable; single source of truth is worth it.
- **Plugin load API drift**: if a future Kilo version changes the default-export shape, only the 4 one-line wrappers change.
- **Kilo bash tool name** is `"bash"` (per docs); `test-enforce.js` already accepts both `"shell"` and `"bash"`, so it is version-tolerant.

## Validation summary for the implementer
All checks in task 6 are non-mutating. Do not run DB writes. If a plugin fails to load, the fix is local to `.kilo/plugin/*.js` (path or export name), never the shared `.opencode` logic.

## Implementation note
This plan only edits/creates config + plugin wrapper files. Switch to an implementation-capable agent to create `kilo.json` and the four `.kilo/plugin/*.js` files and run the validation.