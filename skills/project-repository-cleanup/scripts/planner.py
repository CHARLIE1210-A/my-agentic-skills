#!/usr/bin/env python3
"""
planner.py — Project Cleanup Skill
Turns scanner output into a human-reviewable cleanup plan (JSON).
Does NOT perform any deletions — that is executor.py's job.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# ─── Plan Generation ─────────────────────────────────────────────────────────


def build_action(
    project: dict[str, Any],
    archive_before_delete: bool,
    generate_requirements: bool,
) -> dict[str, Any]:
    """Build a single project action plan entry."""
    steps: list[dict] = []
    total_recover_mb = 0.0

    # Step 1 (optional): generate Python metadata files
    if generate_requirements and project["type"] == "python":
        py_info = project.get("python_info", {})
        missing = []
        if not py_info.get("has_requirements_txt"):
            missing.append("requirements.txt")
        if not py_info.get("has_pyproject_toml"):
            missing.append("pyproject.toml")
        if missing:
            steps.append({
                "step": "generate_python_metadata",
                "description": f"Generate missing Python metadata: {', '.join(missing)}",
                "files_to_generate": missing,
            })

    # Step 2 (optional): archive
    if archive_before_delete and project["recoverable_mb"] > 0:
        archive_name = f"{project['name']}_{datetime.now(timezone.utc).strftime('%Y%m%d')}.tar.gz"
        steps.append({
            "step": "archive_project",
            "description": f"Create compressed archive: {archive_name}",
            "archive_name": archive_name,
            "note": "Archive will be verified before deletion proceeds.",
        })

    # Step 3: delete cleanable paths
    removable = project.get("cleanable", {}).get("removable_paths", [])
    if removable:
        for item in removable:
            steps.append({
                "step": "delete_path",
                "description": f"Remove {item['path']} ({item['category']}, {item['size_mb']} MB)",
                "path": item["path"],
                "abs_path": item["abs_path"],
                "category": item["category"],
                "size_mb": item["size_mb"],
            })
            total_recover_mb += item["size_mb"]

    # Step 4: note large files (do NOT auto-delete — user decides)
    large = project.get("large_files", [])
    if large:
        steps.append({
            "step": "review_large_files",
            "description": (
                f"Found {len(large)} large file(s) totalling "
                f"{sum(f['size_mb'] for f in large):.1f} MB — review manually."
            ),
            "large_files": large,
            "action": "manual_review",  # never auto-delete large files
        })

    # Step 5: generate recovery report
    steps.append({
        "step": "generate_recovery_report",
        "description": "Write recovery report documenting how to recreate environments.",
    })

    return {
        "project_name": project["name"],
        "project_path": project["path"],
        "project_type": project["type"],
        "classification": project["classification"],
        "estimated_recovery_mb": round(total_recover_mb, 2),
        "steps": steps,
    }


def build_plan(
    scan_result: dict[str, Any],
    archive_before_delete: bool = False,
    generate_requirements: bool = True,
    dry_run: bool = True,
    min_recoverable_mb: float = 0,
) -> dict[str, Any]:
    projects = scan_result.get("projects", [])
    actions = []

    for project in projects:
        if project["recoverable_mb"] < min_recoverable_mb:
            continue
        action = build_action(project, archive_before_delete, generate_requirements)
        if action["steps"]:
            actions.append(action)

    total_recover = sum(a["estimated_recovery_mb"] for a in actions)

    warnings: list[str] = []
    if dry_run:
        warnings.append("DRY RUN MODE — no files will be deleted until dry_run is set to false.")
    if archive_before_delete:
        warnings.append(
            "Archive-before-delete is ON. Each project will be zipped before artifacts are removed."
        )

    return {
        "plan_generated_at": datetime.now(timezone.utc).isoformat(),
        "dry_run": dry_run,
        "archive_before_delete": archive_before_delete,
        "total_projects_targeted": len(actions),
        "total_estimated_recovery_mb": round(total_recover, 2),
        "total_estimated_recovery_gb": round(total_recover / 1024, 3),
        "warnings": warnings,
        "requires_approval": True,
        "actions": actions,
    }


def generate_node_dependency_report(project: dict[str, Any]) -> dict[str, Any]:
    """Produce a dependency summary for Node.js projects from package.json data."""
    node_info = project.get("node_info", {})
    path = Path(project["path"]) / "package.json"

    deps: dict[str, Any] = {
        "project": project["name"],
        "type": project["type"],
    }

    if not path.exists():
        deps["error"] = "package.json not found"
        return deps

    try:
        with open(path) as f:
            pkg = json.load(f)
        deps["name"] = pkg.get("name", project["name"])
        deps["version"] = pkg.get("version", "unknown")
        deps["dependencies"] = pkg.get("dependencies", {})
        deps["devDependencies"] = pkg.get("devDependencies", {})
        deps["peerDependencies"] = pkg.get("peerDependencies", {})
        deps["scripts"] = pkg.get("scripts", {})
        deps["dep_count"] = len(deps["dependencies"])
        deps["dev_dep_count"] = len(deps["devDependencies"])
        deps["lock_file"] = (
            "package-lock.json" if node_info.get("has_package_lock")
            else "yarn.lock" if node_info.get("has_yarn_lock")
            else "pnpm-lock.yaml" if node_info.get("has_pnpm_lock")
            else None
        )
    except (json.JSONDecodeError, OSError) as e:
        deps["error"] = str(e)

    return deps


# ─── CLI entry point ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate cleanup plan from scanner output")
    parser.add_argument("scan_json", help="Path to scanner JSON output (or - for stdin)")
    parser.add_argument("--archive", action="store_true", help="Archive before delete")
    parser.add_argument("--no-requirements", action="store_true", help="Skip requirements generation")
    parser.add_argument("--execute", action="store_true", help="Set dry_run=false (execute mode)")
    parser.add_argument("--min-mb", type=float, default=0)
    args = parser.parse_args()

    if args.scan_json == "-":
        scan_result = json.load(sys.stdin)
    else:
        with open(args.scan_json) as f:
            scan_result = json.load(f)

    plan = build_plan(
        scan_result=scan_result,
        archive_before_delete=args.archive,
        generate_requirements=not args.no_requirements,
        dry_run=not args.execute,
        min_recoverable_mb=args.min_mb,
    )
    print(json.dumps(plan, indent=2))
    
    