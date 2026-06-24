#!/usr/bin/env python3
"""
executor.py — Project Cleanup Skill
Executes an approved cleanup plan: archives projects, deletes artifacts,
and writes recovery reports. NEVER runs without explicit approval.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import tarfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("project-cleanup.executor")

# ─── Safety helpers ───────────────────────────────────────────────────────────


def assert_within_root(path: Path, root: Path) -> None:
    """Raise ValueError if path is outside root (prevents path traversal)."""
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        raise ValueError(
            f"Safety check FAILED: {path} is outside root {root}. Aborting."
        )


def is_symlink(path: Path) -> bool:
    return path.is_symlink()


# ─── Archive ─────────────────────────────────────────────────────────────────


def archive_project(
    project_path: Path,
    archive_dir: Path,
    archive_name: str,
) -> dict[str, Any]:
    """Create a compressed archive (.zip on Windows, .tar.gz otherwise)."""
    archive_dir.mkdir(parents=True, exist_ok=True)
    
    # Adjust format based on OS if generic archive name
    is_windows = os.name == "nt"
    if is_windows and archive_name.endswith(".tar.gz"):
        archive_name = archive_name.replace(".tar.gz", ".zip")
        
    archive_path = archive_dir / archive_name

    try:
        if archive_path.suffix == ".zip":
            with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as zipf:
                for root, dirs, files in os.walk(project_path):
                    for file in files:
                        file_path = Path(root) / file
                        if not file_path.is_symlink():
                            zipf.write(file_path, file_path.relative_to(project_path.parent))
        else:
            with tarfile.open(archive_path, "w:gz") as tar:
                tar.add(project_path, arcname=project_path.name)

        # Verify integrity
        sha256 = _file_checksum(archive_path)
        size_mb = round(archive_path.stat().st_size / (1024 ** 2), 2)
        logger.info("Archived %s → %s (%s MB)", project_path.name, archive_path, size_mb)

        return {
            "status": "ok",
            "archive_path": str(archive_path),
            "size_mb": size_mb,
            "sha256": sha256,
        }
    except Exception as exc:
        logger.exception("Archive failed for %s", project_path)
        return {"status": "error", "error": str(exc)}


def _file_checksum(path: Path, algorithm: str = "sha256") -> str:
    h = hashlib.new(algorithm)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ─── Deletion ────────────────────────────────────────────────────────────────


def delete_path(abs_path: str, root: Path) -> dict[str, Any]:
    """Remove a directory or file, with safety checks."""
    p = Path(abs_path)

    if is_symlink(p):
        return {"status": "skipped", "reason": "symlink — not removed for safety"}

    try:
        assert_within_root(p, root)
        if p.resolve() == root.resolve():
            raise ValueError("Safety check FAILED: Attempted to delete root directory itself.")
    except ValueError as e:
        return {"status": "error", "error": str(e)}

    if not p.exists():
        return {"status": "skipped", "reason": "path no longer exists"}

    try:
        if p.is_dir():
            # Workaround for Windows read-only files causing PermissionError
            def remove_readonly(func, path, excinfo):
                import stat
                try:
                    os.chmod(path, stat.S_IWRITE)
                    func(path)
                except Exception as e:
                    logger.debug("Failed to remove read-only attribute on %s: %s", path, e)
            shutil.rmtree(p, onerror=remove_readonly)
        else:
            try:
                p.unlink()
            except PermissionError:
                # Remove read-only on single files
                import stat
                os.chmod(p, stat.S_IWRITE)
                p.unlink()
        logger.info("Deleted %s", p)
        return {"status": "deleted"}
    except Exception as exc:
        logger.exception("Could not delete %s", p)
        return {"status": "error", "error": str(exc)}


# ─── Recovery reports ─────────────────────────────────────────────────────────


def _python_recovery_instructions(project_path: Path, project: dict[str, Any]) -> dict[str, Any]:
    py_info = project.get("python_info", {})
    commands: list[str] = []

    if py_info.get("has_uv_lock"):
        commands = [
            "# Install uv if not present",
            "pip install uv",
            "# Recreate environment from lock file",
            "uv sync",
        ]
        manager = "uv"
    elif py_info.get("has_pipfile"):
        commands = ["pipenv install"]
        manager = "pipenv"
    elif py_info.get("has_pyproject_toml"):
        commands = ["pip install -e ."]
        manager = "pip + pyproject.toml"
    elif py_info.get("has_requirements_txt"):
        commands = [
            "python -m venv .venv",
            "source .venv/bin/activate  # Windows: .venv\\Scripts\\activate",
            "pip install -r requirements.txt",
        ]
        manager = "pip + requirements.txt"
    else:
        commands = [
            "# No dependency file found — check source code imports",
            "python -m venv .venv",
            "source .venv/bin/activate",
            "pip install <packages>",
        ]
        manager = "unknown"

    return {
        "language": "python",
        "package_manager": manager,
        "restore_commands": commands,
        "notes": [
            "Python version not recorded — check .python-version or README.",
            "If requirements.txt was generated by this tool, verify pin versions before running in production.",
        ],
    }


def _node_recovery_instructions(project_path: Path, project: dict[str, Any]) -> dict[str, Any]:
    node_info = project.get("node_info", {})

    if node_info.get("has_pnpm_lock"):
        commands = ["pnpm install"]
        manager = "pnpm"
    elif node_info.get("has_yarn_lock"):
        commands = ["yarn install"]
        manager = "yarn"
    else:
        commands = ["npm install"]
        manager = "npm"

    scripts = node_info.get("scripts", [])
    run_hints = [f"npm run {s}" for s in scripts[:5]]  # show up to 5

    return {
        "language": "nodejs",
        "package_manager": manager,
        "restore_commands": commands,
        "available_scripts": scripts,
        "run_hints": run_hints,
        "notes": [
            "Node version not recorded — check .nvmrc or .node-version if present.",
            "For Next.js: run `npm run dev` to start dev server after install.",
        ],
    }


def _generic_recovery_instructions(project_type: str) -> dict[str, Any]:
    commands_map = {
        "java_maven": ["mvn clean install"],
        "java_gradle": ["./gradlew build"],
        "flutter": ["flutter pub get"],
        "rust": ["cargo build"],
        "go": ["go mod download", "go build ./..."],
        "ruby": ["bundle install"],
        "php": ["composer install"],
        "cpp": [
            "# Compile C source files (e.g. gcc main.c -o main.exe)",
            "# Compile C++ source files (e.g. g++ main.cpp -o main.exe)"
        ],
    }
    return {
        "language": project_type,
        "restore_commands": commands_map.get(project_type, ["# Refer to project README"]),
        "notes": [],
    }


def generate_recovery_report(
    project: dict[str, Any],
    archive_info: dict[str, Any] | None,
    deleted_paths: list[str],
) -> dict[str, Any]:
    project_path = Path(project["path"])
    ptype = project["type"]

    if ptype == "python":
        restore = _python_recovery_instructions(project_path, project)
    elif ptype in ("nodejs", "nextjs", "react"):
        restore = _node_recovery_instructions(project_path, project)
    else:
        restore = _generic_recovery_instructions(ptype)

    return {
        "report_generated_at": datetime.now(timezone.utc).isoformat(),
        "project_name": project["name"],
        "project_path": project["path"],
        "project_type": ptype,
        "classification_at_cleanup": project["classification"],
        "last_modified": project["last_modified"],
        "archive": archive_info,
        "deleted_paths": deleted_paths,
        "restore_instructions": restore,
        "security_reminder": (
            "Do NOT store API keys, passwords, or secrets in .env files committed to archives. "
            "Recreate secrets from your secret manager after restoring."
        ),
    }


# ─── Main executor ────────────────────────────────────────────────────────────


def execute_plan(
    plan: dict[str, Any],
    scan_result: dict[str, Any],
    archive_dir: str = "./project_archives",
    approved: bool = False,
) -> dict[str, Any]:
    """
    Execute an approved cleanup plan.

    Parameters
    ----------
    plan         : Output of planner.build_plan()
    scan_result  : Output of scanner.run_scan() — used to resolve per-project metadata
    archive_dir  : Where to store .tar.gz archives
    approved     : Must be True to proceed (safety gate)
    """
    if not approved:
        return {
            "status": "aborted",
            "reason": "Execution requires explicit approval. Pass approved=True.",
        }

    if plan.get("dry_run", True):
        return {
            "status": "dry_run",
            "reason": "Plan has dry_run=True. Set dry_run=False to execute.",
        }

    root_dir = Path(scan_result.get("root_dir", "/"))
    archive_path = Path(archive_dir).expanduser().resolve()

    # Build quick lookup: project name → scan metadata
    scan_lookup = {p["name"]: p for p in scan_result.get("projects", [])}

    results: list[dict[str, Any]] = []
    log_entries: list[dict] = []
    run_ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    for action in plan.get("actions", []):
        proj_name = action["project_name"]
        proj_path = Path(action["project_path"])
        scan_meta = scan_lookup.get(proj_name, {})

        proj_result: dict[str, Any] = {
            "project": proj_name,
            "path": str(proj_path),
            "steps_executed": [],
            "errors": [],
            "recovery_report": None,
            "archive": None,
        }
        deleted_paths: list[str] = []
        archive_info: dict[str, Any] | None = None

        for step in action.get("steps", []):
            stype = step["step"]

            if stype == "archive_project":
                arc_result = archive_project(proj_path, archive_path, step["archive_name"])
                if arc_result["status"] == "error":
                    proj_result["errors"].append(
                        {"step": stype, "error": arc_result["error"]}
                    )
                    logger.error("Archive failed for %s — skipping deletion.", proj_name)
                    break  # abort cleanup for this project
                archive_info = arc_result
                proj_result["archive"] = arc_result
                proj_result["steps_executed"].append(stype)

            elif stype == "delete_path":
                result = delete_path(step["abs_path"], root_dir)
                log_entries.append({
                    "project": proj_name,
                    "action": "delete",
                    "path": step["abs_path"],
                    "result": result,
                })
                if result["status"] == "deleted":
                    deleted_paths.append(step["abs_path"])
                elif result["status"] == "error":
                    proj_result["errors"].append({"step": stype, "path": step["abs_path"], **result})
                proj_result["steps_executed"].append(f"{stype}:{step['path']}")

            elif stype == "generate_recovery_report":
                report = generate_recovery_report(scan_meta, archive_info, deleted_paths)
                report_file = proj_path / f"CLEANUP_RECOVERY_{run_ts}.json"
                try:
                    with open(report_file, "w") as f:
                        json.dump(report, f, indent=2)
                    proj_result["recovery_report"] = str(report_file)
                    proj_result["recovery_report_data"] = report
                except OSError as exc:
                    # If project dir was archived+deleted, write alongside archive
                    fallback = archive_path / f"{proj_name}_RECOVERY_{run_ts}.json"
                    try:
                        fallback.parent.mkdir(parents=True, exist_ok=True)
                        with open(fallback, "w") as f:
                            json.dump(report, f, indent=2)
                        proj_result["recovery_report"] = str(fallback)
                        proj_result["recovery_report_data"] = report
                    except OSError:
                        proj_result["errors"].append({"step": stype, "error": str(exc)})

                proj_result["steps_executed"].append(stype)

            elif stype in ("generate_python_metadata", "review_large_files"):
                # These are handled by requirements_gen.py and reported only
                proj_result["steps_executed"].append(f"{stype}:noted")

        results.append(proj_result)

    # Write master log
    log_file = Path(f"cleanup_log_{run_ts}.json")
    master_log = {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "plan_summary": {
            "projects_targeted": plan["total_projects_targeted"],
            "estimated_recovery_mb": plan["total_estimated_recovery_mb"],
        },
        "results": results,
        "action_log": log_entries,
    }
    with open(log_file, "w") as f:
        json.dump(master_log, f, indent=2)

    return {
        "status": "complete",
        "log_file": str(log_file),
        "projects_processed": len(results),
        "results": results,
    }


# ─── CLI entry point ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    parser = argparse.ArgumentParser(description="Execute an approved cleanup plan")
    parser.add_argument("plan_json", help="Path to planner JSON output (or - for stdin)")
    parser.add_argument("scan_json", help="Path to scanner JSON output")
    parser.add_argument("--archive-dir", default="./project_archives")
    parser.add_argument(
        "--yes", action="store_true",
        help="Confirm execution (required; otherwise aborts)"
    )
    args = parser.parse_args()

    if args.plan_json == "-":
        plan = json.load(sys.stdin)
    else:
        with open(args.plan_json) as f:
            plan = json.load(f)

    with open(args.scan_json) as f:
        scan = json.load(f)

    result = execute_plan(
        plan=plan,
        scan_result=scan,
        archive_dir=args.archive_dir,
        approved=args.yes,
    )
    print(json.dumps(result, indent=2))