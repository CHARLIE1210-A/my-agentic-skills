---
name: project-cleanup
description: >
  Scans a directory to discover software projects (Python, Node.js, Java, Flutter, React, Next.js,
  and more), analyzes disk usage, classifies project activity, detects cleanable artifacts, generates
  detailed cleanup plans, and safely removes or archives unwanted build artifacts and environments —
  all with human approval and full recovery documentation.

  Use this skill whenever the user wants to: clean up old projects, free disk space from software
  projects, remove node_modules or virtual environments, archive dormant codebases, analyze project
  sizes, generate requirements.txt or pyproject.toml, get a dependency report, identify large files
  in a project folder, or restore/recreate a deleted environment. Trigger even for casual phrasing
  like "clean up my projects folder", "my disk is full from old code", "purge node_modules", or
  "which projects can I archive?".
---

# Project Cleanup Skill

Helps developers reclaim disk space from software projects while preserving the ability to restore
and run them. Operates in three phases: **Scan → Plan → Execute**.

---

## Workflow

### Phase 1 — Scan & Analyze

1. Read `scripts/scanner.py` for the full scanning implementation.
2. Run the scanner against the user-specified root directory.
3. Parse the JSON output and present a human-readable summary table.

### Phase 2 — Generate Cleanup Plan

1. Read `scripts/planner.py` to produce the cleanup plan JSON.
2. Show the plan to the user: projects targeted, space to recover, actions per project.
3. **Always wait for explicit approval before proceeding.**

### Phase 3 — Execute (with approval)

1. Read `scripts/executor.py` for deletion, archival, and recovery-report generation.
2. Archive projects when requested before deleting anything.
3. Write a recovery report (see `references/recovery-report-schema.md`).
4. Log every action to `cleanup_log_<timestamp>.json`.

---

## Input Schema

```json
{
  "root_dir": "/path/to/projects",          // required: directory to scan
  "recursive_depth": 3,                      // optional: how deep to look (default 3)
  "classify_threshold_days": {
    "dormant": 90,                           // days since last modification → Dormant
    "archive_candidate": 365                 // days → Archive Candidate
  },
  "actions": {
    "dry_run": true,                         // if true, only plan — never delete
    "archive_before_delete": false,          // zip project before removing artifacts
    "generate_requirements": true,           // generate requirements.txt / pyproject.toml
    "generate_recovery_report": true
  },
  "filters": {
    "min_recoverable_mb": 50,               // skip projects saving less than this
    "project_types": ["python", "nodejs"]   // optional whitelist; omit = all types
  }
}
```

## Output Schema

```json
{
  "scan_summary": {
    "total_projects": 12,
    "total_size_gb": 4.7,
    "recoverable_gb": 2.1,
    "projects": [ /* see references/project-schema.md */ ]
  },
  "cleanup_plan": {
    "actions": [ /* see references/plan-schema.md */ ],
    "requires_approval": true
  },
  "execution_result": {
    "deleted_paths": [],
    "archived_paths": [],
    "recovery_reports": [],
    "errors": [],
    "log_file": "cleanup_log_20240601_143022.json"
  }
}
```

---

## Quick Reference — Cleanable Artifact Patterns

| Artifact          | Folders / Patterns                                             |
|-------------------|---------------------------------------------------------------|
| Python envs       | `.venv/`, `venv/`, `env/`, `.env/`                            |
| Python cache      | `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `*.pyc`    |
| Node deps         | `node_modules/`                                               |
| Build outputs     | `build/`, `dist/`, `.next/`, `out/`, `target/`               |
| Java/Maven        | `target/`, `.gradle/`, `*.class`, `*.jar` (in build dirs)    |
| Flutter           | `.dart_tool/`, `build/`                                       |
| Large files       | `*.pth`, `*.ckpt`, `*.h5`, `*.bin`, `*.mp4`, `*.zip` > 100MB |
| Temp files        | `tmp/`, `temp/`, `.tmp`, `*.log` (in build dirs)             |

---

## Project Classification Logic

```
Active          → modified within classify_threshold_days.dormant days
Dormant         → modified between dormant and archive_candidate days ago
Archive Candidate → older than archive_candidate days
```

---

## Key Scripts (read before using)

| Script                    | Purpose                                          |
|---------------------------|--------------------------------------------------|
| `scripts/scanner.py`      | Discovery, size analysis, classification         |
| `scripts/planner.py`      | Cleanup plan generation, dependency reporting    |
| `scripts/executor.py`     | Deletion, archival, recovery-report generation   |
| `scripts/requirements_gen.py` | Python import analysis → requirements.txt    |

## Reference Files (read as needed)

| File                                   | Contents                              |
|----------------------------------------|---------------------------------------|
| `references/project-schema.md`        | Full project JSON schema              |
| `references/plan-schema.md`           | Cleanup plan action schema            |
| `references/recovery-report-schema.md`| Recovery report format                |
| `references/detection-heuristics.md`  | How project types are detected        |

---

## Security Considerations

- **Never delete outside root_dir** — all paths are validated against the root before any operation.
- **dry_run defaults to true** — require explicit `"dry_run": false` to perform deletions.
- **Symlinks are never followed** for deletion to prevent traversal attacks.
- **Archive integrity** is verified with a checksum before the original is removed.
- **No credentials or secrets** are read, logged, or included in recovery reports.
  Remind users to store secrets in a vault, not in `.env` files inside archived projects.

---

## Error Handling

- If a directory is not readable, log a warning and continue — never abort the whole scan.
- If archiving fails, abort the delete for that project and report the error.
- If `scripts/requirements_gen.py` cannot parse a file, emit a partial result with a warning flag.
- All errors surface in `execution_result.errors[]` with path, error type, and message.

---

## Logging

Every run writes `cleanup_log_<ISO_timestamp>.json` to the current working directory containing:
- Input parameters
- Full scan results
- All actions taken (or planned, if dry_run)
- Errors and warnings
- Checksums for any archives created