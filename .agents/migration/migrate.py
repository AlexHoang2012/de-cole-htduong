#!/usr/bin/env python3
"""One-shot migration of dbt-labs/dbt-agent-skills (Claude Code plugin layout)
into Antigravity workspace skills under .agents/skills/.

What it does (Phase 2, mechanical part):
  1. Copies every skill directory byte-for-byte from the source package.
     Only relocation: maintaining-dbt-documentation/audit_coverage.py ->
     maintaining-dbt-documentation/scripts/audit_coverage.py (Antigravity
     convention: helper scripts live in scripts/).
  2. Rewrites only the YAML frontmatter of each SKILL.md to the Antigravity
     shape (top-level `name`, `description`, `metadata`). Claude-only fields
     (`allowed-tools`, `user-invocable`, `compatibility`) are preserved
     verbatim under `metadata` with a `claude-` prefix so nothing is lost.
  3. Copies the Apache-2.0 LICENSE.
  4. Writes .agents/migration/source_map.json: dest -> source + source sha256,
     which validate_skills.py uses to classify files as preserved vs adapted.

Body adaptations (Claude-specific instructions) were applied by hand AFTER this
script ran and are documented in MIGRATION_REPORT.md. Re-running this script
would discard them, so it refuses to touch an existing destination unless
--force is given.

The source directory is never modified.

Usage:
    python .agents/migration/migrate.py --src dbt-agent-skills-main [--force]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]          # workspace root
DEST = ROOT / ".agents" / "skills"
MAP_FILE = Path(__file__).resolve().parent / "source_map.json"
PACKAGE_ID = "dbt-labs/dbt-agent-skills"

# Description overrides (everything else keeps the original, Tessl-tuned text).
DESCRIPTION_OVERRIDES = {
    "configuring-dbt-mcp-server": (
        "Generates MCP server configuration JSON, resolves authentication setup, and "
        "validates server connectivity for dbt. Use when setting up, configuring, or "
        "troubleshooting the dbt MCP server for AI tools like Antigravity, Claude Desktop, "
        "Claude Code, Cursor, or VS Code."
    ),
    "auditing-skills": (
        "Internal maintainer skill for the dbt agent skills package. Use when checking "
        "skills for security or quality issues, reviewing audit results from skills.sh "
        "or Tessl, or remediating findings across published skills."
    ),
}

RELOCATE = {
    ("maintaining-dbt-documentation", "audit_coverage.py"): "scripts/audit_coverage.py",
}

FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def find_skills(src: Path) -> dict[str, tuple[Path, str]]:
    found: dict[str, tuple[Path, str]] = {}
    for skill_md in sorted(src.glob("skills/*/skills/*/SKILL.md")):
        found[skill_md.parent.name] = (skill_md.parent, skill_md.parent.parent.parent.name)
    for skill_md in sorted(src.glob(".claude/skills/*/SKILL.md")):
        found[skill_md.parent.name] = (skill_md.parent, "repo-internal")
    return found


def convert_frontmatter(text: str, name: str, group: str, src_rel: str, version: str) -> str:
    m = FM_RE.match(text)
    if not m:
        raise SystemExit(f"{name}: no frontmatter")
    fm = yaml.safe_load(m.group(1))
    body = text[m.end():]

    meta: dict[str, str] = {}
    orig_meta = fm.get("metadata") or {}
    meta["author"] = str(orig_meta.get("author", "dbt-labs"))
    meta["license"] = "Apache-2.0"
    meta["source"] = f"{PACKAGE_ID}@{version}:{src_rel}"
    meta["skill-group"] = group
    for k, v in orig_meta.items():
        if k != "author":
            meta[str(k)] = str(v).lower() if isinstance(v, bool) else str(v)
    if "compatibility" in fm:
        meta["compatibility"] = str(fm["compatibility"])
    if "user-invocable" in fm:
        meta["claude-user-invocable"] = str(fm["user-invocable"]).lower()
    if "allowed-tools" in fm:
        meta["claude-allowed-tools"] = str(fm["allowed-tools"])

    new_fm = {
        "name": fm["name"],
        "description": DESCRIPTION_OVERRIDES.get(name, fm["description"]),
        "metadata": meta,
    }
    dumped = yaml.safe_dump(new_fm, sort_keys=False, allow_unicode=True, width=100000)
    return f"---\n{dumped}---\n{body}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="dbt-agent-skills-main")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    src = (ROOT / args.src).resolve()
    if not (src / "skills").is_dir():
        print(f"source not found: {src}", file=sys.stderr)
        return 2
    version = json.loads((src / "tile.json").read_text(encoding="utf-8"))["version"]

    skills = find_skills(src)
    if DEST.exists() and any(DEST.glob("*/SKILL.md")) and not args.force:
        print(f"{DEST} already contains skills; refusing to overwrite hand adaptations (use --force)",
              file=sys.stderr)
        return 2

    mapping: dict[str, dict] = {}
    for name, (sdir, group) in skills.items():
        ddir = DEST / name
        for f in sorted(p for p in sdir.rglob("*") if p.is_file()):
            rel = f.relative_to(sdir).as_posix()
            out_rel = RELOCATE.get((name, rel), rel)
            out = ddir / out_rel
            out.parent.mkdir(parents=True, exist_ok=True)
            if rel == "SKILL.md":
                text = f.read_text(encoding="utf-8")
                out.write_text(
                    convert_frontmatter(text, name, group, sdir.relative_to(src).as_posix(), version),
                    encoding="utf-8", newline="\n")
            else:
                shutil.copy2(f, out)
            mapping[out.relative_to(ROOT).as_posix()] = {
                "source": f.relative_to(ROOT).as_posix(),
                "source_sha256": sha256(f),
                "skill": name,
                "relocated": out_rel != rel,
            }

    lic_src = src / "LICENSE"
    lic_dst = DEST / "LICENSE"
    shutil.copy2(lic_src, lic_dst)
    mapping[lic_dst.relative_to(ROOT).as_posix()] = {
        "source": lic_src.relative_to(ROOT).as_posix(),
        "source_sha256": sha256(lic_src), "skill": None, "relocated": False,
    }

    MAP_FILE.write_text(json.dumps({"package": PACKAGE_ID, "version": version,
                                    "source_root": src.relative_to(ROOT).as_posix(),
                                    "files": mapping}, indent=1), encoding="utf-8")
    print(f"migrated {len(skills)} skills, {len(mapping)} files -> {DEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
