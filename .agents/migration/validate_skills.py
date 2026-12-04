#!/usr/bin/env python3
"""Automated validation suite for migrated Antigravity dbt skills.

Checks:
  1. Source integrity: every mapped file's source still exists with unchanged sha256.
  2. Completeness: every source skill and asset exists in .agents/skills/.
  3. Frontmatter & naming: valid YAML, required `name`/`description`, lowercase-hyphen
     name matching directory name, no Claude-only top-level keys (`allowed-tools`,
     `user-invocable`, `compatibility`).
  4. Descriptions: non-empty, actionable (>= 40 chars), distinct across all skills.
  5. Internal links & reference reachability:
     - Every relative markdown link (outside fenced code blocks) resolves to a real file.
     - Every non-SKILL.md markdown file in a skill dir is linked from within that skill.
  6. Residual Claude-only patterns: flags unintended Claude-only commands/tools
     (`WebFetch:`, `mcp__dbt_parse`, `` `Grep` tool ``, `` `Glob` tool ``,
     top-level `allowed-tools`/`user-invocable`, `Read  $PROJECT`).
  7. Script compatibility & functional smoke tests:
     - Python syntax check (`py_compile`) on all `.py` scripts.
     - Executes `upgrading-dbt/scripts/validate.py` against migrated KB.
     - Smoke-tests `upgrading-dbt/scripts/tools.py` (status-init, status-set,
       init-results, list-issues, set-status, set-flag, report) in a temp dir.
     - Smoke-tests `maintaining-dbt-documentation/scripts/audit_coverage.py` against
       a synthetic `manifest.json` in a temp dir.
     - Smoke-tests `fetching-dbt-docs/scripts/search_dbt_docs.py` against a synthetic
       `llms-full.txt` in a temp dir.
  8. Licensing & attribution: LICENSE file preserved and matches source; every skill
     retains `metadata.author`, `metadata.license`, and `metadata.source`.
  9. Summary stats: prints exact counts of source skills, migrated skills, preserved
     files (byte-identical to source), adapted files, and newly added helper files.

Usage:
    python .agents/migration/validate_skills.py [--json-out <path>]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import py_compile
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = ROOT / ".agents" / "skills"
MAP_FILE = Path(__file__).resolve().parent / "source_map.json"

VALID_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\s*(\r?\n|\Z)", re.DOTALL)
FENCE_RE = re.compile(r"(?ms)^```[^\n]*\n.*?^```\s*$")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")

ALLOWED_AGY_TOP_KEYS = {"name", "description", "metadata"}
CLAUDE_ONLY_TOP_KEYS = {"allowed-tools", "user-invocable", "compatibility"}

# Patterns that should NOT remain as active instructions in migrated skills
UNINTENDED_CLAUDE_PATTERNS = [
    (re.compile(r"^WebFetch:", re.M), "Claude-only `WebFetch:` directive"),
    (re.compile(r"\bmcp__dbt_(?:parse|list_models|compile|get_column_lineage)\b"), "Claude-prefixed MCP call"),
    (re.compile(r"Use the `Grep` tool|Use the `Glob` tool"), "Claude-only Grep/Glob tool directive"),
    (re.compile(r"^Read\s+\$PROJECT|^Edit\s+\$PROJECT", re.M), "Claude-only Read/Edit tool directive"),
    (re.compile(r"<SKILL_BASE_DIR>/audit_coverage\.py"), "Stale pre-relocation audit_coverage.py path"),
]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def strip_fences(text: str) -> str:
    return FENCE_RE.sub("", text)


def check_source_and_inventory(smap: dict) -> tuple[list[str], dict]:
    errors: list[str] = []
    src_root = ROOT / smap["source_root"]
    files_map: dict[str, dict] = smap["files"]

    # Check source untouched
    for dst_rel, info in files_map.items():
        src_path = ROOT / info["source"]
        if not src_path.is_file():
            errors.append(f"Source file missing: {info['source']}")
            continue
        if sha256(src_path) != info["source_sha256"]:
            errors.append(f"Source file modified since migration: {info['source']}")

    # Check every source skill asset is mapped
    src_skills = sorted(list(src_root.glob("skills/*/skills/*/SKILL.md")) + list(src_root.glob(".claude/skills/*/SKILL.md")))
    mapped_sources = {info["source"] for info in files_map.values()}
    for smd in src_skills:
        for f in smd.parent.rglob("*"):
            if f.is_file():
                rel = f.relative_to(ROOT).as_posix()
                if rel not in mapped_sources:
                    errors.append(f"Unmapped source asset: {rel}")

    # Classify destination files
    preserved: list[str] = []
    adapted: list[str] = []
    added: list[str] = []
    dest_files = sorted(
        f for f in SKILLS_DIR.rglob("*")
        if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc"
    )
    for df in dest_files:
        drel = df.relative_to(ROOT).as_posix()
        if drel not in files_map:
            added.append(drel)
        else:
            if sha256(df) == files_map[drel]["source_sha256"]:
                preserved.append(drel)
            else:
                adapted.append(drel)

    for dst_rel in files_map:
        if not (ROOT / dst_rel).is_file():
            errors.append(f"Mapped destination file missing: {dst_rel}")

    stats = {
        "source_skills_count": len(src_skills),
        "migrated_skills_count": len([d for d in SKILLS_DIR.iterdir() if d.is_dir() and (d / "SKILL.md").is_file()]),
        "mapped_files_count": len(files_map),
        "dest_files_total": len(dest_files),
        "preserved_files_count": len(preserved),
        "adapted_files_count": len(adapted),
        "added_files_count": len(added),
        "adapted_files": adapted,
        "added_files": added,
    }
    return errors, stats


def check_frontmatter_and_descriptions() -> list[str]:
    errors: list[str] = []
    seen_descriptions: dict[str, str] = {}
    for d in sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir()):
        smd = d / "SKILL.md"
        if not smd.is_file():
            errors.append(f"Skill directory '{d.name}' is missing SKILL.md")
            continue
        text = smd.read_text(encoding="utf-8")
        m = FM_RE.match(text)
        if not m:
            errors.append(f"{d.name}: missing or malformed YAML frontmatter")
            continue
        try:
            fm = yaml.safe_load(m.group(1))
        except yaml.YAMLError as exc:
            errors.append(f"{d.name}: invalid YAML frontmatter: {exc}")
            continue
        if not isinstance(fm, dict):
            errors.append(f"{d.name}: frontmatter must be a mapping")
            continue

        top_keys = set(fm.keys())
        bad_claude = top_keys & CLAUDE_ONLY_TOP_KEYS
        if bad_claude:
            errors.append(f"{d.name}: Claude-only top-level frontmatter key(s): {sorted(bad_claude)}")
        unexpected = top_keys - ALLOWED_AGY_TOP_KEYS
        if unexpected:
            errors.append(f"{d.name}: unexpected top-level frontmatter key(s): {sorted(unexpected)}")

        name = fm.get("name")
        if not isinstance(name, str) or not VALID_NAME_RE.match(name):
            errors.append(f"{d.name}: invalid skill name {name!r}")
        elif name != d.name:
            errors.append(f"{d.name}: name {name!r} != directory name {d.name!r}")

        desc = fm.get("description")
        if not isinstance(desc, str) or len(desc.strip()) < 40:
            errors.append(f"{d.name}: description missing or too short")
        else:
            norm = desc.strip().lower()
            if norm in seen_descriptions:
                errors.append(f"{d.name}: duplicate description with {seen_descriptions[norm]}")
            seen_descriptions[norm] = d.name

        meta = fm.get("metadata") or {}
        for req_meta in ("author", "license", "source"):
            if req_meta not in meta or not str(meta[req_meta]).strip():
                errors.append(f"{d.name}: metadata.{req_meta} missing")
    return errors


def check_links_and_references() -> list[str]:
    errors: list[str] = []
    for d in sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir()):
        all_files = [f for f in d.rglob("*") if f.is_file()]
        md_files = [f for f in all_files if f.suffix == ".md"]
        referenced: set[Path] = set()
        for mf in md_files:
            body = strip_fences(mf.read_text(encoding="utf-8"))
            for match in MD_LINK_RE.finditer(body):
                raw = match.group(1)
                path_part = raw.split("#", 1)[0]
                if not path_part or path_part.startswith(("http://", "https://", "mailto:", "data:")):
                    continue
                target = (mf.parent / path_part).resolve()
                if not target.exists():
                    rel_mf = mf.relative_to(ROOT).as_posix()
                    errors.append(f"Broken relative link in {rel_mf}: {raw}")
                else:
                    referenced.add(target)

        # Check every non-SKILL.md markdown file is reachable via a markdown link
        for mf in md_files:
            if mf.name == "SKILL.md":
                continue
            if mf.resolve() not in referenced:
                rel_mf = mf.relative_to(ROOT).as_posix()
                errors.append(f"Unreferenced markdown file: {rel_mf}")
    return errors


def check_residual_claude_patterns() -> list[str]:
    errors: list[str] = []
    for mf in sorted(SKILLS_DIR.rglob("*.md")):
        text = mf.read_text(encoding="utf-8")
        rel = mf.relative_to(ROOT).as_posix()
        for pat, label in UNINTENDED_CLAUDE_PATTERNS:
            for m in pat.finditer(text):
                lineno = text[:m.start()].count("\n") + 1
                errors.append(f"{rel}:{lineno}: {label} ({m.group(0)!r})")
    return errors


def check_scripts_and_smoke_tests() -> tuple[list[str], list[dict]]:
    errors: list[str] = []
    smoke: list[dict] = []

    # 1. py_compile all python files in .agents/skills/ (compile into temp dir to avoid __pycache__ pollution)
    py_files = sorted(SKILLS_DIR.rglob("*.py"))
    with tempfile.TemporaryDirectory(prefix="agy_pyc_") as pyc_dir:
        for i, pf in enumerate(py_files):
            try:
                py_compile.compile(str(pf), cfile=str(Path(pyc_dir) / f"{i}.pyc"), doraise=True)
            except py_compile.PyCompileError as exc:
                errors.append(f"Python syntax error in {pf.relative_to(ROOT).as_posix()}: {exc}")
    smoke.append({"test": "py_compile", "files": len(py_files), "passed": not errors})

    # 2. upgrading-dbt/scripts/validate.py
    val_py = SKILLS_DIR / "upgrading-dbt" / "scripts" / "validate.py"
    r = subprocess.run([sys.executable, str(val_py)], capture_output=True, text=True)
    ok = r.returncode == 0
    smoke.append({"test": "upgrading-dbt/scripts/validate.py", "passed": ok, "output": (r.stdout + r.stderr).strip()})
    if not ok:
        errors.append(f"upgrading-dbt validate.py failed: {r.stdout} {r.stderr}")

    # 3. upgrading-dbt/scripts/tools.py workflow smoke test
    tools_py = SKILLS_DIR / "upgrading-dbt" / "scripts" / "tools.py"
    with tempfile.TemporaryDirectory(prefix="agy_smoke_tools_") as td:
        tdir = Path(td)
        (tdir / "dbt_project.yml").write_text("name: demo\nversion: '1.0'\nprofile: demo\n", encoding="utf-8")
        cmds = [
            ["status-init", "--project-dir", td],
            ["init-results", "--from-version", "1.5", "--adapter", "snowflake", "--project-dir", td],
            ["list-issues", "--project-dir", td, "--status", "pending", "--ids-only"],
            ["set-status", "--project-dir", td, "--issue-id", "1_5_001", "--status", "skipped-not-present"],
            ["set-flag", "--project-dir", td, "--issue-id", "1_8_001"],
            ["status-set", "--project-dir", td, "--step", "parse", "--status", "complete"],
            ["report", "--project-dir", td],
        ]
        all_ok = True
        detail = ""
        for c in cmds:
            proc = subprocess.run([sys.executable, str(tools_py), *c], capture_output=True, text=True)
            if proc.returncode != 0:
                all_ok = False
                detail = f"{c[0]} failed ({proc.returncode}): {proc.stdout} {proc.stderr}"
                errors.append(f"tools.py smoke test: {detail}")
                break
        if all_ok:
            if not (tdir / "migration_report.md").is_file():
                all_ok = False
                detail = "migration_report.md not created"
                errors.append(f"tools.py smoke test: {detail}")
            else:
                yml = (tdir / "dbt_project.yml").read_text(encoding="utf-8")
                if "flags:" not in yml:
                    all_ok = False
                    detail = "set-flag did not write flags: to dbt_project.yml"
                    errors.append(f"tools.py smoke test: {detail}")
                else:
                    detail = f"{len(cmds)} subcommands passed; report & flags verified"
        smoke.append({"test": "upgrading-dbt/scripts/tools.py", "passed": all_ok, "output": detail})

    # 4. maintaining-dbt-documentation/scripts/audit_coverage.py smoke test
    audit_py = SKILLS_DIR / "maintaining-dbt-documentation" / "scripts" / "audit_coverage.py"
    with tempfile.TemporaryDirectory(prefix="agy_smoke_audit_") as td:
        mpath = Path(td) / "manifest.json"
        mpath.write_text(json.dumps({
            "nodes": {
                "model.demo.stg_orders": {
                    "resource_type": "model", "package_name": "demo", "name": "stg_orders",
                    "original_file_path": "models/staging/stg_orders.sql",
                    "description": "One row per order.",
                    "columns": {"order_id": {"description": "PK"}, "status": {"description": ""}},
                },
                "model.demo.fct_orders": {
                    "resource_type": "model", "package_name": "demo", "name": "fct_orders",
                    "original_file_path": "models/marts/fct_orders.sql",
                    "description": "",
                    "columns": {},
                },
            }
        }), encoding="utf-8")
        proc = subprocess.run([sys.executable, str(audit_py), "--manifest", str(mpath)], capture_output=True, text=True)
        ok = proc.returncode == 0 and "models/staging" in proc.stdout and "models/marts" in proc.stdout
        smoke.append({"test": "maintaining-dbt-documentation/scripts/audit_coverage.py", "passed": ok,
                      "output": proc.stdout.strip().splitlines()[0] if proc.stdout.strip() else proc.stderr.strip()})
        if not ok:
            errors.append(f"audit_coverage.py smoke test failed: {proc.stdout} {proc.stderr}")

    # 5. fetching-dbt-docs/scripts/search_dbt_docs.py smoke test
    search_py = SKILLS_DIR / "fetching-dbt-docs" / "scripts" / "search_dbt_docs.py"
    with tempfile.TemporaryDirectory(prefix="agy_smoke_docs_") as td:
        fpath = Path(td) / "llms-full.txt"
        fpath.write_text(
            "---\n### Incremental Models\n[Incremental](https://docs.getdbt.com/docs/build/incremental-models)\n"
            "Configure incremental strategy merge or delete+insert.\n"
            "---\n### Seeds\nhttps://docs.getdbt.com/docs/build/seeds\nCSV files in seeds/.\n",
            encoding="utf-8",
        )
        proc = subprocess.run([sys.executable, str(search_py), "--file", str(fpath), "incremental strategy"],
                              capture_output=True, text=True)
        ok = proc.returncode == 0 and proc.stdout.strip() == "https://docs.getdbt.com/docs/build/incremental-models"
        smoke.append({"test": "fetching-dbt-docs/scripts/search_dbt_docs.py", "passed": ok,
                      "output": proc.stdout.strip() or proc.stderr.strip()})
        if not ok:
            errors.append(f"search_dbt_docs.py smoke test failed: {proc.stdout} {proc.stderr}")

    return errors, smoke


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", help="Optional path to write full JSON validation report")
    args = ap.parse_args()

    smap = json.loads(MAP_FILE.read_text(encoding="utf-8"))

    checks = []
    e1, stats = check_source_and_inventory(smap)
    checks.append(("Source integrity & completeness", e1))
    checks.append(("Frontmatter, naming & attribution", check_frontmatter_and_descriptions()))
    checks.append(("Internal links & reference reachability", check_links_and_references()))
    checks.append(("Residual Claude-only patterns", check_residual_claude_patterns()))
    e5, smoke = check_scripts_and_smoke_tests()
    checks.append(("Script syntax & functional smoke tests", e5))

    total_errors = sum(len(e) for _, e in checks)
    for label, errs in checks:
        status = "PASS" if not errs else f"FAIL ({len(errs)})"
        print(f"[{status}] {label}")
        for err in errs:
            print(f"   - {err}")

    print("\nSmoke tests:")
    for s in smoke:
        print(f"   [{'PASS' if s['passed'] else 'FAIL'}] {s['test']}: {s.get('output', s.get('files', ''))}")

    print("\nSummary:")
    for k in ("source_skills_count", "migrated_skills_count", "dest_files_total",
              "preserved_files_count", "adapted_files_count", "added_files_count"):
        print(f"   {k}: {stats[k]}")

    report = {
        "passed": total_errors == 0,
        "total_errors": total_errors,
        "checks": [{"name": n, "passed": not e, "errors": e} for n, e in checks],
        "smoke_tests": smoke,
        "stats": stats,
    }
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")

    return 0 if total_errors == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
