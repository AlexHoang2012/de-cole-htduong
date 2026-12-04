# dbt-agent-skills → Google Antigravity Migration Report

- **Source package:** `dbt-labs/dbt-agent-skills` v`1.6.4` (Apache-2.0 License, dbt Labs)
- **Source directory:** [`dbt-agent-skills-main/`](dbt-agent-skills-main/) *(note: the prompt referenced `./dbt-agent-skills/`; the actual unmodified repository in this workspace is `./dbt-agent-skills-main/`)*
- **Destination directory:** [`.agents/skills/`](.agents/skills/)
- **Traceability & tooling:** [`.agents/migration/migrate.py`](.agents/migration/migrate.py), [`.agents/migration/source_map.json`](.agents/migration/source_map.json), [`.agents/migration/validate_skills.py`](.agents/migration/validate_skills.py)
- **Status:** Complete — **17/17 skills migrated**, **5/5 validation checks PASS**, **5/5 functional smoke tests PASS**, original source **100% unmodified** (SHA-256 verified).

---

## 1. Original Source Inventory

Recursive analysis of `dbt-agent-skills-main/` identified **17 skills** organized across 3 Claude Code plugin bundles plus 1 repo-internal maintainer skill, alongside repository tooling, tests, and evaluation harnesses:

| Category | Source Path | Count / Contents |
| :--- | :--- | :--- |
| **Plugin `dbt`** (`v1.6.0`) | `dbt-agent-skills-main/skills/dbt/skills/*` | **12 skills** (48 files: 12 `SKILL.md`, 33 references, 2 scripts, 1 script-doc) |
| **Plugin `dbt-migration`** (`v1.3.9`) | `dbt-agent-skills-main/skills/dbt-migration/skills/*` | **3 skills** (134 files: 3 `SKILL.md`, 10 reference docs, 54 compiled JSON KB bundles, 67 KB YAML/schema files, 2 Python scripts) |
| **Plugin `dbt-extras`** (`v1.2.0`) | `dbt-agent-skills-main/skills/dbt-extras/skills/*` | **1 skill** (5 files: 1 `SKILL.md`, 4 reference docs) |
| **Repo-internal skill** | `dbt-agent-skills-main/.claude/skills/auditing-skills` | **1 skill** (1 `SKILL.md`, marked `metadata.internal: true`) |
| **License & repo docs** | `LICENSE`, `README.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `RELEASING.md`, `tile.json` | Apache-2.0 license (preserved into `.agents/skills/LICENSE`), marketplace/Tessl metadata |
| **Claude/Cursor plugin manifests** | `.claude-plugin/marketplace.json`, `.cursor-plugin/marketplace.json`, `skills/*/.claude-plugin/plugin.json`, `skills/dbt/.cursor-plugin/plugin.json` | Marketplace packaging descriptors (not used by Antigravity workspace discovery) |
| **Repo scripts, tests & evals** | `scripts/validate_repo.py`, `scripts/dbt-skills-install`, `tests/*`, `evals/*`, `.github/workflows/*` | Upstream CI validation, Claude Code `dbt_packages` installer, and eval harness (left untouched in source) |

**Total skill assets in source:** 188 files across 17 skills + 1 `LICENSE` = **189 mapped source files**.

### Cross-Skill Dependency Map (Discovered in Phase 1)

```mermaid
flowchart LR
    maint[maintaining-dbt-documentation] --> run[running-dbt-commands]
    maint --> ae[using-dbt-for-analytics-engineering]
    info[querying-the-dbt-information-schema] --> maint
    ts[troubleshooting-dbt-job-errors] --> ae
    ae --> nlq[answering-natural-language-questions-with-dbt]
    ae --> mesh[working-with-dbt-mesh]
    mesh --> unit[adding-dbt-unit-test]
    mesh --> sl[building-dbt-semantic-layer]
    mesh --> ae
    xplat[migrating-dbt-project-across-platforms] --> unit
    xplat --> v2[migrating-dbt-core-to-v2]
```

**Architecture Decision (Phase 3):** All 17 skills were kept as independent directories under `.agents/skills/<skill-name>/`. Merging independent skills would degrade Antigravity's progressive disclosure (loading unrelated instructions into context) and blur activation boundaries; every skill's original `skill-group` (`dbt`, `dbt-migration`, `dbt-extras`, `repo-internal`) is preserved in `metadata.skill-group` for organizational clarity.

---

## 2. List of Migrated Skills

| # | Skill Name | Original Group | Files | Adaptation Summary |
| :-: | :--- | :--- | :-: | :--- |
| 1 | `adding-dbt-unit-test` | `dbt` | 14 | Frontmatter converted; all 13 references preserved byte-for-byte |
| 2 | `answering-natural-language-questions-with-dbt` | `dbt` | 1 | Frontmatter converted; workflow & Mermaid flow preserved |
| 3 | `auditing-skills` | `repo-internal` | 1 | Frontmatter converted; description clarified as internal maintainer skill; workspace validator command added |
| 4 | `building-dbt-semantic-layer` | `dbt` | 5 | Frontmatter converted; all 4 references (latest/legacy spec, time spine, best practices) preserved |
| 5 | `configuring-dbt-mcp-server` | `dbt` | 4 | Frontmatter + description updated; Antigravity added to decision flow, client prompt, and Client-Specific Setup |
| 6 | `creating-mermaid-dbt-dag` | `dbt-extras` | 5 | Frontmatter converted; Tool Scope added; `Grep`/`Glob` and `mcp__dbt__*` references adapted |
| 7 | `fetching-dbt-docs` | `dbt` | 3 | Frontmatter converted; `WebFetch:` adapted; cross-platform `scripts/search_dbt_docs.py` added alongside `search-dbt-docs.sh` |
| 8 | `maintaining-dbt-documentation` | `dbt` | 2 | Frontmatter converted; `audit_coverage.py` relocated to `scripts/audit_coverage.py`; Windows `python` note & Tool Scope added |
| 9 | `migrating-dbt-core-to-v2` | `dbt-migration` | 4 | Frontmatter converted; `WebFetch` GitHub search adapted; Tool Scope added; all 3 references preserved |
| 10 | `migrating-dbt-project-across-platforms` | `dbt-migration` | 4 | Frontmatter converted; all 3 references preserved |
| 11 | `querying-the-dbt-information-schema` | `dbt` | 2 | Frontmatter converted; `references/view-columns.md` preserved |
| 12 | `running-dbt-commands` | `dbt` | 1 | Frontmatter converted; full CLI reference preserved |
| 13 | `troubleshooting-dbt-job-errors` | `dbt` | 2 | Frontmatter converted; `mcp__dbt_*` calls adapted; `discovering-data` cross-skill reference clarified |
| 14 | `upgrading-dbt` | `dbt-migration` | 126 | Frontmatter converted; Local profile updated for Antigravity (`run_command`, `read_file`/`edit_file`); `tools.py` fixed for Windows venvs + UTF-8; all 67 KB YAML/schema files & 54 JSON bundles preserved |
| 15 | `using-dbt-for-analytics-engineering` | `dbt` | 9 | Frontmatter converted; Tool Scope added; all 7 references + `scripts/review_run_results.md` preserved |
| 16 | `using-dbt-state` | `dbt` | 1 | Frontmatter converted; full dbt State reference preserved |
| 17 | `working-with-dbt-mesh` | `dbt` | 5 | Frontmatter converted; all 4 references preserved |

---

## 3. Source-to-Destination Mapping

Full per-file SHA-256 traceability is recorded in [`.agents/migration/source_map.json`](.agents/migration/source_map.json). Summary mapping:

| Source Path (`dbt-agent-skills-main/...`) | Destination Path (`.agents/skills/...`) | Status |
| :--- | :--- | :--- |
| `skills/dbt/skills/<name>/` (12 skills) | `.agents/skills/<name>/` | Migrated (frontmatter + targeted adaptations) |
| `skills/dbt-migration/skills/<name>/` (3 skills) | `.agents/skills/<name>/` | Migrated (frontmatter + targeted adaptations) |
| `skills/dbt-extras/skills/creating-mermaid-dbt-dag/` | `.agents/skills/creating-mermaid-dbt-dag/` | Migrated (frontmatter + targeted adaptations) |
| `.claude/skills/auditing-skills/` | `.agents/skills/auditing-skills/` | Migrated (frontmatter + targeted adaptations) |
| `skills/dbt/skills/maintaining-dbt-documentation/audit_coverage.py` | `.agents/skills/maintaining-dbt-documentation/scripts/audit_coverage.py` | Relocated to `scripts/` (byte-identical content) |
| `LICENSE` | `.agents/skills/LICENSE` | Preserved byte-for-byte (Apache-2.0) |
| *(new cross-platform companion)* | `.agents/skills/fetching-dbt-docs/scripts/search_dbt_docs.py` | Added (Python port of `search-dbt-docs.sh`) |

---

## 4. Preserved Capabilities (Phase 4 dbt Verification)

All business logic, SQL conventions, decision trees, execution sequences, security boundaries (`Handling External Content`, `Credential Security`), code templates, and reference guides from the source package are preserved verbatim. Verification against the dbt capability checklist (strictly reflecting what the source supports, without inventing missing functionality):

| dbt Capability Area | Supported in Source? | Covered By Migrated Skills |
| :--- | :--- | :--- |
| **Project initialization (`dbt init`)** | **No** (not in source) | Not invented; only `dbt_project.yml` & `profiles.yml` configuration/migration are covered (`configuring-dbt-mcp-server`, `migrating-dbt-project-across-platforms`, `upgrading-dbt`) |
| **Model development** | **Yes** | `using-dbt-for-analytics-engineering` (`planning-dbt-models.md`), `running-dbt-commands` |
| **Source & staging models** | **Yes** | `using-dbt-for-analytics-engineering` (`discovering-data.md`, `planning-dbt-models.md`), `maintaining-dbt-documentation`, `creating-mermaid-dbt-dag` |
| **Intermediate & mart layers** | **Yes** | `using-dbt-for-analytics-engineering`, `answering-natural-language-questions-with-dbt`, `building-dbt-semantic-layer`, `working-with-dbt-mesh` |
| **SQL development & optimization** | **Yes** | `using-dbt-for-analytics-engineering` (CTEs, `--limit`, deferral, `dbt clone`, BigQuery partitioning), `migrating-dbt-project-across-platforms`, `migrating-dbt-core-to-v2` (static analysis), `using-dbt-state` |
| **Incremental models** | **Yes** | `adding-dbt-unit-test` (`special-cases-incremental-model.md`), `running-dbt-commands` (`--full-refresh`), `using-dbt-for-analytics-engineering`, `using-dbt-state` |
| **Snapshots** | **Partial** (referenced only) | Covered as a resource type / state / unit-test boundary in `running-dbt-commands`, `adding-dbt-unit-test`, `querying-the-dbt-information-schema`, `using-dbt-state`, `upgrading-dbt` (no dedicated snapshot-authoring guide in source) |
| **Materializations** | **Yes** | `adding-dbt-unit-test` (ephemeral, incremental, materialized view caveats), `using-dbt-state` (views vs tables vs incremental), `upgrading-dbt`, `using-dbt-for-analytics-engineering` |
| **Schema & data tests (+ unit tests)** | **Yes** | `adding-dbt-unit-test` (all 5 warehouse type guides + caveats), `using-dbt-for-analytics-engineering` (`writing-data-tests.md`), `migrating-dbt-project-across-platforms` (`generating-unit-tests.md`) |
| **Documentation generation & coverage** | **Yes** | `maintaining-dbt-documentation` (`scripts/audit_coverage.py`), `using-dbt-for-analytics-engineering` (`writing-documentation.md`), `querying-the-dbt-information-schema`, `fetching-dbt-docs` |
| **Lineage & dependency analysis** | **Yes** | `creating-mermaid-dbt-dag` (4-tier fallback), `using-dbt-for-analytics-engineering` (`evaluating-impact-of-a-dbt-model-change.md`), `querying-the-dbt-information-schema` |
| **CI/CD & dbt Cloud/platform jobs** | **Yes** | `troubleshooting-dbt-job-errors`, `upgrading-dbt` (`migration_jobs.json`), `adding-dbt-unit-test` (CI exclusion), `using-dbt-state`, `configuring-dbt-mcp-server` |
| **Debugging & troubleshooting** | **Yes** | `using-dbt-for-analytics-engineering` (`debugging-dbt-errors.md`, `review_run_results.md`), `troubleshooting-dbt-job-errors`, `migrating-dbt-core-to-v2`, `configuring-dbt-mcp-server` (`troubleshooting.md`) |
| **Data quality & governance** | **Yes** | `working-with-dbt-mesh` (contracts, versions, groups, access, cross-project refs), `querying-the-dbt-information-schema` (`dbt check`), `building-dbt-semantic-layer` |
| **dbt Core, Fusion (v2) & Cloud/platform** | **Yes** | `running-dbt-commands` (3 CLI flavors), `migrating-dbt-core-to-v2`, `migrating-dbt-project-across-platforms`, `upgrading-dbt` (v1.3–1.7 → 1.12, Local + Studio profiles), `using-dbt-state` |

---

## 5. Adapted Claude-Specific Functionality

| Claude Feature / Pattern | Affected Files | Antigravity Adaptation |
| :--- | :--- | :--- |
| Top-level `allowed-tools`, `user-invocable`, `compatibility` YAML fields | All 17 `SKILL.md` files | Normalized top-level YAML to Antigravity's `name`, `description`, `metadata`; preserved original fields under `metadata.claude-allowed-tools`, `metadata.claude-user-invocable`, `metadata.compatibility` alongside `author`, `license`, `source`, `skill-group`. |
| Per-skill `allowed-tools` enforcement | `creating-mermaid-dbt-dag`, `maintaining-dbt-documentation`, `migrating-dbt-core-to-v2`, `upgrading-dbt`, `using-dbt-for-analytics-engineering` | Added a `## Tool scope (Antigravity)` behavioral rule section preserving exact tool/command boundaries without inventing a non-existent enforcement mechanism. |
| `WebFetch:` / `WebFetch(...)` tool calls | `fetching-dbt-docs/SKILL.md`, `migrating-dbt-core-to-v2/SKILL.md` | Adapted to Antigravity URL reading / `search_web` / terminal `curl` or PowerShell `Invoke-RestMethod` (noting sandbox network approval). |
| Claude MCP tool prefixing (`mcp__dbt__get_lineage_dev`, `mcp__dbt_parse`, etc.) | `creating-mermaid-dbt-dag/references/using-get-lineage*.md`, `troubleshooting-dbt-job-errors/SKILL.md` | Replaced active calls with standard dbt MCP tool names (`parse`, `list_models`, `compile`, `get_column_lineage`, `get_lineage_dev`, `get_lineage`) invoked via Antigravity's dbt MCP server / `call_mcp_tool`, noting Claude's prefix for reference. |
| Claude tool names (`Grep`, `Glob`, `Read`, `Edit`, `Bash`) | `creating-mermaid-dbt-dag/references/parsing-code-directly.md`, `upgrading-dbt/SKILL.md`, `upgrading-dbt/references/exec-local.md` | Adapted to Antigravity equivalents (`read_file`, `edit_file`, `run_command`, workspace search tools) and resolved `$SKILL_DIR` to `.agents/skills/<skill-name>`. |
| MCP client setup list lacked Antigravity | `configuring-dbt-mcp-server/SKILL.md` | Added **Antigravity** to the description, Mermaid decision flowchart, client selection question, and `## Client-Specific Setup` (`~/.gemini/config/mcp_config.json`, `plugins/<name>/mcp_config.json`, Stdio & Streamable HTTP transports, UI verification via `Additional Options (...) → MCP Servers`). All Claude/Cursor/VS Code guides were preserved. |
| Bash-only doc search script on Windows | `fetching-dbt-docs/SKILL.md`, `scripts/search_dbt_docs.py` | Preserved `scripts/search-dbt-docs.sh` verbatim and added a line-for-line Python port (`scripts/search_dbt_docs.py`) using only stdlib for Windows/PowerShell compatibility. |
| Root-level Python helper script | `maintaining-dbt-documentation/SKILL.md`, `scripts/audit_coverage.py` | Relocated `audit_coverage.py` into `scripts/audit_coverage.py` per Antigravity skill layout convention, updated all references, and added Windows `python` note. |
| POSIX-only venv paths & locale-dependent I/O | `upgrading-dbt/scripts/tools.py` | Added `_venv_executable()` (`Scripts/*.exe` on Windows vs `bin/*` on POSIX) and explicit `encoding="utf-8"` on all `read_text()`/`write_text()` calls so the script works reliably on Windows. |
| Cross-skill stale name `discovering-data skill` | `troubleshooting-dbt-job-errors/SKILL.md` | Clarified to point to `using-dbt-for-analytics-engineering` → `references/discovering-data.md` (where `discovering-data` actually lives). |
| Repo validator reference in maintainer skill | `auditing-skills/SKILL.md` | Added `python .agents/migration/validate_skills.py` alongside `uv run scripts/validate_repo.py`. |

---

## 6. Unsupported Features and Workarounds

| Source Feature | Why Unsupported in Antigravity | Workaround / Alternative |
| :--- | :--- | :--- |
| **`allowed-tools` hard sandbox allowlist** | Antigravity does not enforce per-skill tool allowlists from `SKILL.md` frontmatter. | Preserved original allowlist under `metadata.claude-allowed-tools` and documented explicit behavioral constraints in `## Tool scope (Antigravity)` sections. |
| **`user-invocable: false` slash-command suppression** | Antigravity discovers workspace skills via progressive disclosure (descriptions injected into system prompt) and does not use Claude's `user-invocable` frontmatter toggle. | Preserved under `metadata.claude-user-invocable: 'false'`; clear `description` fields govern model activation. |
| **Claude Code plugin marketplace (`.claude-plugin/marketplace.json`)** | Antigravity uses `.agents/skills/` (workspace) or `plugins/<name>/plugin.json` (Antigravity plugin format), not Anthropic's `marketplace.schema.json`. | Installed directly as workspace-level Antigravity skills in `.agents/skills/` so all 17 skills are auto-discovered without extra config. |
| **`scripts/dbt-skills-install` (`npx skills add --agent claude-code`)** | Hardcodes `--agent claude-code` and targets `dbt_packages` skill installation into `.claude/skills/`. | Left untouched in `dbt-agent-skills-main/scripts/`. To install skills from `dbt_packages` into Antigravity, copy or symlink them into `.agents/skills/<skill-name>/`. |
| **`superpowers:writing-skills` framework (`CLAUDE.md`)** | Claude Code marketplace plugin referenced in source contributor docs. | Not required at runtime for using skills; follow Antigravity's `agy-customizations` skill guide when authoring new skills. |
| **dbt platform Studio profile (`load_skill_resource_file`, `dbt_command`)** | Specific to dbt Cloud Studio's shell-less hosted agent runtime. | Preserved `upgrading-dbt/references/exec-platform.md` for completeness; Antigravity automatically selects the Local profile (`references/exec-local.md`) because `run_command` provides shell access. |
| **Source `evals/` harness** | Built around Claude CLI / `skill_eval` runner (`uv` project). | Preserved untouched in `dbt-agent-skills-main/evals/`; Antigravity validation is provided by `.agents/migration/validate_skills.py`. |

---

## 7. Missing Files or Unresolved Dependencies

- **Missing source skill files:** **None** (all 188 skill files + `LICENSE` accounted for and verified).
- **Source path naming discrepancy:** The request specified `./dbt-agent-skills/`, whereas the directory present in this workspace is `./dbt-agent-skills-main/`. The migration read from `./dbt-agent-skills-main/` without renaming or modifying it.
- **Unresolved external runtime dependencies on this host (documented, not blockers for migration):**
  - `dbt` CLI (`dbt-core`, `dbtf`/Fusion, or dbt Cloud CLI) is not installed on `PATH` in this workspace.
  - `uv` / `uvx` is not installed on `PATH` (required at runtime by `configuring-dbt-mcp-server`, `migrating-dbt-core-to-v2` autofix, `building-dbt-semantic-layer` legacy upgrade, and `upgrading-dbt` `autofix`/`parse`).
  - `bash` and `jq` are not installed on `PATH` in this Windows sandbox (mitigated for `fetching-dbt-docs` via `scripts/search_dbt_docs.py`; JSON inspection commands using `jq` can be run with Python or PowerShell `ConvertFrom-Json`).
  - `dbt-mcp` MCP server is not currently configured/authenticated in `~/.gemini/config/mcp_config.json` (requires user's dbt project path and optional dbt Cloud credentials).
  - Live network calls (`docs.getdbt.com`, `api.github.com`, `dbt-migrate-1x` via `uvx`) are blocked inside the default terminal sandbox and require user approval outside the sandbox when executed.

---

## 8. Validation Results

Executed `python .agents/migration/validate_skills.py`:

| Validation Suite | Result | Details |
| :--- | :---: | :--- |
| Source integrity & completeness | **PASS** | 17/17 source skills mapped, 189/189 source files verified unchanged (SHA-256 match) |
| Frontmatter, naming & attribution | **PASS** | 17/17 valid YAML, valid lowercase-hyphen names matching directory names, unique descriptions, `author`/`license`/`source` present, 0 Claude-only top-level keys |
| Internal links & reference reachability | **PASS** | 0 broken relative markdown links; 100% of non-`SKILL.md` markdown references reachable |
| Residual Claude-only patterns | **PASS** | 0 unintended Claude-only directives remaining |
| Script syntax & functional smoke tests | **PASS** | All 5 sub-checks passed (below) |

### Functional Smoke Tests Executed

| Test | Result | Verified Output |
| :--- | :---: | :--- |
| `py_compile` across all `.agents/skills/**/*.py` | **PASS** | 4/4 Python scripts compiled cleanly |
| `upgrading-dbt/scripts/validate.py` | **PASS** | `OK: 66 issue files valid (unique ids + sort_order, bands consistent).` |
| `upgrading-dbt/scripts/tools.py` (7 subcommands) | **PASS** | `status-init`, `init-results`, `list-issues`, `set-status`, `set-flag`, `status-set`, `report` all succeeded in temp project; `migration_report.md` and `flags:` in `dbt_project.yml` verified |
| `maintaining-dbt-documentation/scripts/audit_coverage.py` | **PASS** | Parsed synthetic `manifest.json`, reported `Model description coverage: 1/2 (50%)` |
| `fetching-dbt-docs/scripts/search_dbt_docs.py` | **PASS** | Parsed synthetic `llms-full.txt`, returned exact matching URL |

### File Accounting

- **Total source skills discovered:** 17 (16 published + 1 internal)
- **Total skills migrated:** 17
- **Total destination files in `.agents/skills/`:** 190
  - **Preserved byte-for-byte from source:** 167 (including `LICENSE` and relocated `scripts/audit_coverage.py`)
  - **Adapted for Antigravity / cross-platform compatibility:** 22 (17 `SKILL.md` + 4 reference docs + `upgrading-dbt/scripts/tools.py`)
  - **Newly added companion files:** 1 (`fetching-dbt-docs/scripts/search_dbt_docs.py`)

---

## 9. Remaining Risks

1. **Advisory-only tool scope:** Because Antigravity has no per-skill `allowed-tools` enforcement, adherence to read-only or command-restricted scopes relies on agent compliance with the `## Tool scope (Antigravity)` instructions.
2. **POSIX shell idioms in preserved reference snippets:** Several preserved reference files (e.g., `using-dbt-for-analytics-engineering/references/evaluating-impact-of-a-dbt-model-change.md`, `migrating-dbt-project-across-platforms/references/generating-unit-tests.md`, `running-dbt-commands/SKILL.md`) contain `jq`, `grep`, `comm`, and `/tmp/...` bash examples. On Windows PowerShell without Git Bash/WSL, the agent should translate those ad-hoc commands to PowerShell or Python equivalents.
3. **Live execution paths untested without `uv`/`dbt`/credentials:** `upgrading-dbt/scripts/tools.py` subcommands `autofix` and `parse`, live dbt MCP calls, and live `dbt` CLI commands could not be executed in this workspace because `uv`, `dbt`, and dbt Cloud credentials are not installed.
4. **Upstream `discovering-data` naming inside sibling references:** `using-dbt-for-analytics-engineering/references/writing-data-tests.md` (line 9) and `writing-documentation.md` (line 5) still say "using discovering-data" — left unmodified to preserve reference fidelity since `discovering-data.md` sits in the exact same `references/` directory.

---

## 10. Invoking Each Skill in Antigravity

Antigravity automatically discovers all 17 skills from `.agents/skills/*/SKILL.md` via **progressive disclosure** (only `name` and `description` load upfront; the full `SKILL.md` loads when relevant). Invoke any skill naturally by describing the task or naming the skill directly:

| Skill | Example Prompt to Activate in Antigravity |
| :--- | :--- |
| `using-dbt-for-analytics-engineering` | *"Build a new `fct_orders` model from `stg_orders` and `stg_payments`, add data tests, and validate with `dbt show`."* |
| `running-dbt-commands` | *"Build `stg_orders` and its downstream models with `--select` and inspect `run_results.json`."* |
| `adding-dbt-unit-test` | *"Add dbt unit tests for the edge cases in `dim_customers`."* |
| `answering-natural-language-questions-with-dbt` | *"What was total revenue by region last quarter? Use our dbt Semantic Layer."* |
| `building-dbt-semantic-layer` | *"Create a semantic model and cumulative revenue metric for `fct_orders`."* |
| `configuring-dbt-mcp-server` | *"Help me configure the local dbt MCP server in Antigravity."* |
| `fetching-dbt-docs` | *"Fetch the official dbt docs on incremental merge strategies."* |
| `maintaining-dbt-documentation` | *"Audit documentation coverage for `models/staging` and draft missing YAML descriptions."* |
| `querying-the-dbt-information-schema` | *"Use dbt v2 information schema (`dbt show --info`) to list models with no tests."* |
| `troubleshooting-dbt-job-errors` | *"Our nightly dbt Cloud job failed with a schema mismatch — help diagnose the root cause."* |
| `using-dbt-state` | *"Why is my view with `select *` rebuilding every time with dbt State enabled?"* |
| `working-with-dbt-mesh` | *"I need to rename a column on a public mart model used by BI dashboards — set up a v2 model version with contracts."* |
| `migrating-dbt-core-to-v2` | *"Triage our dbt Core to dbt v2 (Fusion) migration errors starting with `dbt-autofix`."* |
| `migrating-dbt-project-across-platforms` | *"Migrate this dbt project from Snowflake to Databricks using dbt Fusion."* |
| `upgrading-dbt` | *"Upgrade this dbt 1.5 Snowflake project to dbt 1.12."* |
| `creating-mermaid-dbt-dag` | *"Generate a Mermaid lineage diagram for `fct_orders` including upstream sources."* |
| `auditing-skills` | *"Audit our migrated dbt skills for security and Tessl quality findings."* |
