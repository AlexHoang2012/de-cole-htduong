# de-cole-htduong — Antigravity dbt Agent Skills

Cole K24 DE workspace with the complete **`dbt-labs/dbt-agent-skills` (v1.6.4)** package migrated to native **Google Antigravity Agent Skills** under [`.agents/skills/`](.agents/skills/).

> **Attribution & License:** Original skills authored by **dbt Labs** (`dbt-labs/dbt-agent-skills`, Apache-2.0 License). See [`.agents/skills/LICENSE`](.agents/skills/LICENSE) and [`MIGRATION_REPORT.md`](MIGRATION_REPORT.md) for full provenance and adaptation details. The original unmodified upstream repository remains in [`dbt-agent-skills-main/`](dbt-agent-skills-main/).

---

## Directory Layout

```text
.
├── .agents/
│   ├── skills/                     # 17 Antigravity workspace skills (auto-discovered)
│   │   ├── LICENSE                 # Apache-2.0 (preserved from dbt-labs/dbt-agent-skills)
│   │   ├── adding-dbt-unit-test/
│   │   ├── answering-natural-language-questions-with-dbt/
│   │   ├── auditing-skills/
│   │   ├── building-dbt-semantic-layer/
│   │   ├── configuring-dbt-mcp-server/
│   │   ├── creating-mermaid-dbt-dag/
│   │   ├── fetching-dbt-docs/
│   │   ├── maintaining-dbt-documentation/
│   │   ├── migrating-dbt-core-to-v2/
│   │   ├── migrating-dbt-project-across-platforms/
│   │   ├── querying-the-dbt-information-schema/
│   │   ├── running-dbt-commands/
│   │   ├── troubleshooting-dbt-job-errors/
│   │   ├── upgrading-dbt/
│   │   ├── using-dbt-for-analytics-engineering/
│   │   ├── using-dbt-state/
│   │   └── working-with-dbt-mesh/
│   └── migration/
│       ├── migrate.py              # Reproducible copy & frontmatter conversion script
│       ├── source_map.json         # Source-to-destination SHA-256 traceability manifest
│       └── validate_skills.py      # Automated validation & smoke-test suite
├── dbt-agent-skills-main/          # Original untouched source package
├── MIGRATION_REPORT.md             # Full migration audit & capability report
└── README.md
```

---

## Installation

### Option 1: Workspace-Level (Already Active Here)

Antigravity automatically discovers skills placed in `.agents/skills/*/SKILL.md` in any workspace root. No additional registration is needed when opening this repository in Antigravity.

To copy the migrated skills into another dbt repository:

```powershell
# PowerShell (from this workspace)
Copy-Item -Recurse -Force .agents\skills <path-to-your-dbt-project>\.agents\skills
```

```bash
# macOS / Linux
mkdir -p /path/to/your-dbt-project/.agents
cp -R .agents/skills /path/to/your-dbt-project/.agents/skills
```

### Option 2: Global Installation (All Workspaces)

Copy the skill folders into `~/.gemini/config/skills/`:

```powershell
# Windows PowerShell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.gemini\config\skills" | Out-Null
Copy-Item -Recurse -Force .agents\skills\* "$env:USERPROFILE\.gemini\config\skills\"
```

```bash
# macOS / Linux
mkdir -p ~/.gemini/config/skills
cp -R .agents/skills/* ~/.gemini/config/skills/
```

---

## Prerequisites & Optional Configuration

The skills work immediately for code reading, SQL authoring, YAML modeling, documentation, and planning. To enable live execution features, install the relevant tools:

| Tool | Required By | Install / Docs |
| :--- | :--- | :--- |
| **Python 3.10+ (`pyyaml`)** | `maintaining-dbt-documentation`, `fetching-dbt-docs` (Windows), `upgrading-dbt`, validation suite | Already installed (`Python 3.12` + `PyYAML`) |
| **`dbt` CLI** (Core, Fusion/v2, or Cloud CLI) | `running-dbt-commands`, `using-dbt-for-analytics-engineering`, `adding-dbt-unit-test`, `querying-the-dbt-information-schema`, `migrating-*` | https://docs.getdbt.com/docs/core/installation-overview |
| **`uv` / `uvx`** | `configuring-dbt-mcp-server` (`uvx dbt-mcp`), `migrating-dbt-core-to-v2` (`dbt-autofix`), `upgrading-dbt` (`autofix`, `parse`) | https://docs.astral.sh/uv/getting-started/installation/ |
| **dbt MCP Server** *(optional, recommended)* | Semantic Layer queries, Discovery lineage, dbt Cloud Admin API job troubleshooting, managed CLI tools | Configure in `~/.gemini/config/mcp_config.json` (see below or ask Antigravity to run `configuring-dbt-mcp-server`) |

### Configuring the dbt MCP Server in Antigravity

Add an entry under `mcpServers` in `~/.gemini/config/mcp_config.json` (Windows: `%USERPROFILE%\.gemini\config\mcp_config.json`):

```json
{
  "mcpServers": {
    "dbt": {
      "command": "uvx",
      "args": ["dbt-mcp"],
      "env": {
        "DBT_PROJECT_DIR": "C:/path/to/your/dbt/project",
        "DBT_PATH": "C:/path/to/dbt"
      }
    }
  }
}
```

> Never commit literal dbt Cloud tokens into version-controlled files; use environment variables (`${DBT_TOKEN}`) or a gitignored `.env` file (`"args": ["--env-file", "/path/to/.env", "dbt-mcp"]`). Verify connected tools in Antigravity via **Additional Options (...) → MCP Servers**.

---

## Available Skills (17)

| Group | Skill | Purpose |
| :--- | :--- | :--- |
| `dbt` | `using-dbt-for-analytics-engineering` | Model planning, SQL development, data discovery, tests, impact analysis, local debugging |
| `dbt` | `running-dbt-commands` | Formatting/running `dbt build`, `show`, `list`, selectors, deferral across Core / Fusion / Cloud CLI |
| `dbt` | `adding-dbt-unit-test` | Authoring YAML unit tests (`dict`/`csv`/`sql`), incremental/ephemeral/versioned edge cases, warehouse types |
| `dbt` | `answering-natural-language-questions-with-dbt` | Answering business/KPI questions via Semantic Layer, compiled SQL, discovery, or manifest fallback |
| `dbt` | `building-dbt-semantic-layer` | Creating/editing MetricFlow semantic models, metrics, dimensions, entities, and time spines (latest & legacy specs) |
| `dbt` | `configuring-dbt-mcp-server` | Setting up local or remote `dbt-mcp` for Antigravity, Claude, Cursor, and VS Code |
| `dbt` | `fetching-dbt-docs` | Fetching `.md` dbt docs pages and searching `llms.txt` / `llms-full.txt` |
| `dbt` | `maintaining-dbt-documentation` | Auditing manifest doc coverage (`scripts/audit_coverage.py`) and drafting missing descriptions per folder |
| `dbt` | `querying-the-dbt-information-schema` | Querying dbt v2 project metadata with `dbt show --info`, `{{ info_schema() }}`, and `dbt check` |
| `dbt` | `troubleshooting-dbt-job-errors` | Diagnosing dbt Cloud / platform job failures via Admin API, logs, `run_results.json`, and git history |
| `dbt` | `using-dbt-state` | Configuring and debugging server-backed dbt State reuse, cloning, and `lag_tolerance` |
| `dbt` | `working-with-dbt-mesh` | Breaking-change governance, model versions, contracts, access/groups, and cross-project dbt Mesh refs |
| `dbt-migration` | `migrating-dbt-core-to-v2` | Running `dbt-autofix` and triaging remaining dbt Core → dbt v2 (Fusion) errors |
| `dbt-migration` | `migrating-dbt-project-across-platforms` | Cross-warehouse SQL migration (e.g. Snowflake ↔ Databricks) with dbt Fusion |
| `dbt-migration` | `upgrading-dbt` | Upgrading dbt v1.3–1.7 projects to dbt 1.12 using the 66-issue knowledge base and `scripts/tools.py` |
| `dbt-extras` | `creating-mermaid-dbt-dag` | Generating color-coded Mermaid DAG lineage diagrams (MCP → manifest → code fallback) |
| `repo-internal` | `auditing-skills` | Auditing published skills against `skills.sh` security scanners and Tessl quality rubrics |

---

## Validation & Testing

Run the automated validation suite (checks source integrity, YAML frontmatter, naming, link resolution, residual Claude-only patterns, Python compilation, and functional smoke tests for all helper scripts):

```bash
python .agents/migration/validate_skills.py
```

### Testing Skills Live in Antigravity

1. **Discovery check:** Start a new Antigravity chat in this workspace and ask: *"List all dbt skills available in this workspace."* Confirm all 17 skills under `.agents/skills/` appear.
2. **Progressive disclosure check:** Ask a domain-specific prompt — for example:
   - *"Add a dbt unit test for an incremental model on Snowflake"* → activates `adding-dbt-unit-test` and loads only `references/special-cases-incremental-model.md` and `references/warehouse-snowflake-data-types.md`.
   - *"Generate a Mermaid DAG for `fct_orders`"* → activates `creating-mermaid-dbt-dag`.
   - *"Configure the dbt MCP server for Antigravity"* → activates `configuring-dbt-mcp-server` with Antigravity `mcp_config.json` instructions.
3. **Helper script check:** Run `python .agents/skills/upgrading-dbt/scripts/validate.py` (verifies all 66 KB YAML files) and `python .agents/migration/validate_skills.py` (runs end-to-end smoke tests).
