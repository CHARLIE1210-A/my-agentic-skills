#!/usr/bin/env python3
"""
scanner.py — Project Cleanup Skill
Discovers and analyzes software projects under a root directory.
Returns structured JSON consumed by planner.py and the AI agent.
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("project-cleanup.scanner")

# ─── Constants ────────────────────────────────────────────────────────────────

CLEANABLE_DIRS: dict[str, str] = {
    ".venv": "python_env",
    "venv": "python_env",
    "env": "python_env",
    ".env": "python_env",
    "__pycache__": "python_cache",
    ".pytest_cache": "python_cache",
    ".mypy_cache": "python_cache",
    ".ruff_cache": "python_cache",
    "node_modules": "node_deps",
    ".next": "build",
    "out": "build",
    "build": "build",
    "dist": "build",
    "target": "build",
    ".gradle": "build",
    ".dart_tool": "build",
    "tmp": "temp",
    "temp": "temp",
    ".tmp": "temp",
    ".ipynb_checkpoints": "temp",
}

LARGE_FILE_EXTENSIONS: set[str] = {
    ".pth", ".ckpt", ".h5", ".pb", ".bin", ".safetensors",  # ML models
    ".pkl", ".joblib",                                         # serialized objects
    ".mp4", ".avi", ".mkv", ".mov",                           # video
    ".zip", ".tar", ".gz", ".bz2", ".7z",                     # archives
    ".csv", ".parquet", ".feather", ".hdf5",                  # datasets
}

LARGE_FILE_THRESHOLD_MB = 50

PROJECT_MARKERS: dict[str, list[str]] = {
    "python": ["pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "Pipfile"],
    "nodejs": ["package.json"],
    "nextjs": ["next.config.js", "next.config.mjs", "next.config.ts"],
    "react": ["src/App.jsx", "src/App.tsx", "src/App.js"],
    "java_maven": ["pom.xml"],
    "java_gradle": ["build.gradle", "build.gradle.kts"],
    "flutter": ["pubspec.yaml"],
    "rust": ["Cargo.toml"],
    "go": ["go.mod"],
    "ruby": ["Gemfile"],
    "php": ["composer.json"],
    "cpp": ["Makefile", "CMakeLists.txt"],
}

# Next.js implies React, so order matters for labeling
PRIORITY_DETECTION_ORDER = [
    "nextjs", "flutter", "java_maven", "java_gradle",
    "rust", "go", "ruby", "php", "nodejs", "react", "python", "cpp",
]

# ─── Helpers ──────────────────────────────────────────────────────────────────


def dir_size_bytes(path: Path) -> int:
    """Return total size in bytes of a directory tree, skipping unreadable entries."""
    total = 0
    try:
        for entry in path.rglob("*"):
            try:
                if entry.is_file() and not entry.is_symlink():
                    total += entry.stat().st_size
            except (OSError, PermissionError):
                pass
    except (OSError, PermissionError):
        pass
    return total


def bytes_to_mb(b: int) -> float:
    return round(b / (1024 ** 2), 2)


def last_modified_ts(path: Path) -> float:
    """Walk the directory and return the most recent mtime (excluding cleanable dirs)."""
    # Note: kept for backward compatibility if needed, but not used in scan_project
    latest = path.stat().st_mtime
    try:
        for entry in path.rglob("*"):
            if any(part in CLEANABLE_DIRS for part in entry.parts):
                continue
            try:
                mtime = entry.stat().st_mtime
                if mtime > latest:
                    latest = mtime
            except (OSError, PermissionError):
                pass
    except (OSError, PermissionError):
        pass
    return latest


def classify_project(last_modified: datetime, thresholds: dict[str, int]) -> str:
    now = datetime.now(timezone.utc)
    if last_modified.tzinfo is None:
        last_modified = last_modified.replace(tzinfo=timezone.utc)
    days_old = (now - last_modified).days
    if days_old >= thresholds.get("archive_candidate", 365):
        return "archive_candidate"
    if days_old >= thresholds.get("dormant", 90):
        return "dormant"
    return "active"


def detect_project_type(project_dir: Path) -> str:
    if (project_dir / "pyvenv.cfg").exists():
        return "python_env"
    for ptype in PRIORITY_DETECTION_ORDER:
        markers = PROJECT_MARKERS.get(ptype, [])
        if any((project_dir / m).exists() for m in markers):
            # Extra check: nextjs is nodejs but has next config
            if ptype == "nodejs":
                # Verify it's not a Next.js project already caught above
                if any((project_dir / m).exists()
                       for m in PROJECT_MARKERS["nextjs"]):
                    continue
            return ptype
    # Check for C/C++ files
    try:
        for entry in project_dir.iterdir():
            if entry.is_file() and entry.suffix.lower() in (".c", ".cpp", ".cc", ".h", ".hpp"):
                return "cpp"
    except (OSError, PermissionError):
        pass

    # Check for Java files
    try:
        for entry in project_dir.iterdir():
            if entry.is_file() and entry.suffix.lower() in (".java", ".class"):
                return "java"
    except (OSError, PermissionError):
        pass

    # Check for Python files
    try:
        for entry in project_dir.iterdir():
            if entry.is_file() and entry.suffix.lower() in (".py", ".ipynb"):
                return "python"
    except (OSError, PermissionError):
        pass

    return "unknown"


def find_large_files(project_dir: Path, threshold_mb: float = LARGE_FILE_THRESHOLD_MB) -> list[dict]:
    # Note: kept for backward compatibility, but scan_project uses optimized walk
    results = []
    threshold_bytes = int(threshold_mb * 1024 * 1024)
    try:
        for f in project_dir.rglob("*"):
            if any(part in CLEANABLE_DIRS for part in f.relative_to(project_dir).parts):
                continue
            try:
                if f.is_file() and not f.is_symlink() and f.stat().st_size >= threshold_bytes:
                    if f.suffix.lower() in LARGE_FILE_EXTENSIONS:
                        results.append({
                            "path": str(f.relative_to(project_dir)),
                            "size_mb": bytes_to_mb(f.stat().st_size),
                            "type": f.suffix.lstrip("."),
                        })
            except (OSError, PermissionError):
                pass
    except (OSError, PermissionError):
        pass
    return sorted(results, key=lambda x: x["size_mb"], reverse=True)


def analyze_cleanable(project_dir: Path) -> dict[str, Any]:
    # Note: kept for backward compatibility, but scan_project uses optimized walk
    categories: dict[str, int] = {
        "python_env": 0, "python_cache": 0, "node_deps": 0,
        "build": 0, "temp": 0,
        "cpp_build": 0,
    }
    removable_paths: list[dict] = []

    cleanable_exts = {
        ".exe": "cpp_build",
        ".o": "cpp_build",
        ".obj": "cpp_build",
        ".out": "cpp_build",
        ".pdb": "cpp_build",
        ".ilk": "cpp_build",
        ".gch": "cpp_build",
        ".class": "build",
    }

    try:
        for entry in project_dir.iterdir():
            name = entry.name
            if entry.is_dir() and not entry.is_symlink():
                if name in CLEANABLE_DIRS:
                    category = CLEANABLE_DIRS[name]
                    size = dir_size_bytes(entry)
                    categories[category] = categories.get(category, 0) + size
                    removable_paths.append({
                        "path": str(entry.relative_to(project_dir)),
                        "abs_path": str(entry),
                        "category": category,
                        "size_mb": bytes_to_mb(size),
                    })
            elif entry.is_file() and not entry.is_symlink():
                suffix = entry.suffix.lower()
                if suffix in cleanable_exts:
                    category = cleanable_exts[suffix]
                    size = entry.stat().st_size
                    categories[category] = categories.get(category, 0) + size
                    removable_paths.append({
                        "path": str(entry.relative_to(project_dir)),
                        "abs_path": str(entry),
                        "category": category,
                        "size_mb": bytes_to_mb(size),
                    })
    except (OSError, PermissionError):
        pass

    # Also catch nested __pycache__ directories
    try:
        for pycache in project_dir.rglob("__pycache__"):
            if pycache.is_dir() and not pycache.is_symlink():
                # Only add if not already captured above
                if pycache.parent == project_dir:
                    continue
                size = dir_size_bytes(pycache)
                categories["python_cache"] += size
                removable_paths.append({
                    "path": str(pycache.relative_to(project_dir)),
                    "abs_path": str(pycache),
                    "category": "python_cache",
                    "size_mb": bytes_to_mb(size),
                })
    except (OSError, PermissionError):
        pass

    total_recoverable = sum(categories.values())
    return {
        "by_category": {k: bytes_to_mb(v) for k, v in categories.items()},
        "total_recoverable_mb": bytes_to_mb(total_recoverable),
        "removable_paths": sorted(removable_paths, key=lambda x: x["size_mb"], reverse=True),
    }


def check_python_files(project_dir: Path) -> dict[str, bool]:
    return {
        "has_requirements_txt": (project_dir / "requirements.txt").exists(),
        "has_pyproject_toml": (project_dir / "pyproject.toml").exists(),
        "has_pipfile": (project_dir / "Pipfile").exists(),
        "has_uv_lock": (project_dir / "uv.lock").exists(),
        "has_setup_py": (project_dir / "setup.py").exists(),
    }


def check_node_files(project_dir: Path) -> dict[str, Any]:
    pkg_path = project_dir / "package.json"
    info: dict[str, Any] = {
        "has_package_json": pkg_path.exists(),
        "has_package_lock": (project_dir / "package-lock.json").exists(),
        "has_yarn_lock": (project_dir / "yarn.lock").exists(),
        "has_pnpm_lock": (project_dir / "pnpm-lock.yaml").exists(),
    }
    if pkg_path.exists():
        try:
            with open(pkg_path) as f:
                pkg = json.load(f)
            info["name"] = pkg.get("name", "")
            info["version"] = pkg.get("version", "")
            info["scripts"] = list(pkg.get("scripts", {}).keys())
            info["dep_count"] = len(pkg.get("dependencies", {})) + len(pkg.get("devDependencies", {}))
        except (json.JSONDecodeError, OSError):
            info["package_json_error"] = "Could not parse package.json"
    return info


def scan_project(project_dir: Path, thresholds: dict[str, int]) -> dict[str, Any]:
    project_type = detect_project_type(project_dir)
    
    if project_type == "python_env":
        total_size = dir_size_bytes(project_dir)
        try:
            latest_mtime = project_dir.stat().st_mtime
        except OSError:
            latest_mtime = 0.0
        try:
            last_mod_dt = datetime.fromtimestamp(latest_mtime, tz=timezone.utc)
        except (OSError, ValueError):
            last_mod_dt = datetime.now(timezone.utc)
        
        classification = classify_project(last_mod_dt, thresholds)
        size_mb = bytes_to_mb(total_size)
        
        cleanable = {
            "by_category": {"python_env": size_mb},
            "total_recoverable_mb": size_mb,
            "removable_paths": [
                {
                    "path": ".",
                    "abs_path": str(project_dir),
                    "category": "python_env",
                    "size_mb": size_mb,
                }
            ]
        }
        return {
            "name": project_dir.name,
            "path": str(project_dir),
            "type": "python_env",
            "classification": classification,
            "last_modified": last_mod_dt.isoformat(),
            "total_size_mb": size_mb,
            "recoverable_mb": size_mb,
            "cleanable": cleanable,
            "large_files": [],
        }

    total_size = 0
    try:
        latest_mtime = project_dir.stat().st_mtime
    except OSError:
        latest_mtime = 0.0

    large_files = []
    removable_paths = []
    
    categories = {
        "python_env": 0, "python_cache": 0, "node_deps": 0,
        "build": 0, "temp": 0,
        "cpp_build": 0,
    }
    
    cleanable_exts = {
        ".exe": "cpp_build",
        ".o": "cpp_build",
        ".obj": "cpp_build",
        ".out": "cpp_build",
        ".pdb": "cpp_build",
        ".ilk": "cpp_build",
        ".gch": "cpp_build",
        ".class": "build",
    }
    
    threshold_bytes = int(LARGE_FILE_THRESHOLD_MB * 1024 * 1024)
    
    for root, dirs, files in os.walk(project_dir):
        root_path = Path(root)
        
        # Prune .git and cleanable directories from traversal
        for d in list(dirs):
            if d == ".git":
                dirs.remove(d)
                continue
                
            is_cleanable = False
            if d in CLEANABLE_DIRS:
                is_cleanable = True
                category = CLEANABLE_DIRS[d]
            elif d == "__pycache__":
                is_cleanable = True
                category = "python_cache"
                
            if is_cleanable:
                dirs.remove(d)  # Don't recurse
                cleanable_path = root_path / d
                size = dir_size_bytes(cleanable_path)
                categories[category] += size
                removable_paths.append({
                    "path": str(cleanable_path.relative_to(project_dir)),
                    "abs_path": str(cleanable_path),
                    "category": category,
                    "size_mb": bytes_to_mb(size),
                })
                total_size += size
                
        # Process files in the current pruned directory
        for f in files:
            file_path = root_path / f
            try:
                if file_path.is_symlink():
                    continue
                stat_val = file_path.stat()
                size = stat_val.st_size
                total_size += size
                
                mtime = stat_val.st_mtime
                if mtime > latest_mtime:
                    latest_mtime = mtime
                    
                if size >= threshold_bytes and file_path.suffix.lower() in LARGE_FILE_EXTENSIONS:
                    large_files.append({
                        "path": str(file_path.relative_to(project_dir)),
                        "size_mb": bytes_to_mb(size),
                        "type": file_path.suffix.lstrip("."),
                    })
                    
                suffix = file_path.suffix.lower()
                if suffix in cleanable_exts:
                    cat = cleanable_exts[suffix]
                    categories[cat] += size
                    removable_paths.append({
                        "path": str(file_path.relative_to(project_dir)),
                        "abs_path": str(file_path),
                        "category": cat,
                        "size_mb": bytes_to_mb(size),
                    })
            except (OSError, PermissionError):
                pass

    try:
        last_mod_dt = datetime.fromtimestamp(latest_mtime, tz=timezone.utc)
    except (OSError, ValueError):
        last_mod_dt = datetime.now(timezone.utc)

    total_recoverable = sum(categories.values())
    cleanable = {
        "by_category": {k: bytes_to_mb(v) for k, v in categories.items()},
        "total_recoverable_mb": bytes_to_mb(total_recoverable),
        "removable_paths": sorted(removable_paths, key=lambda x: x["size_mb"], reverse=True),
    }
    
    classification = classify_project(last_mod_dt, thresholds)
    
    project: dict[str, Any] = {
        "name": project_dir.name,
        "path": str(project_dir),
        "type": project_type,
        "classification": classification,
        "last_modified": last_mod_dt.isoformat(),
        "total_size_mb": bytes_to_mb(total_size),
        "recoverable_mb": cleanable["total_recoverable_mb"],
        "cleanable": cleanable,
        "large_files": sorted(large_files, key=lambda x: x["size_mb"], reverse=True),
    }

    if project_type == "python":
        project["python_info"] = check_python_files(project_dir)
    elif project_type in ("nodejs", "nextjs", "react"):
        project["node_info"] = check_node_files(project_dir)

    return project


def is_project_root(path: Path) -> bool:
    """Return True if path looks like a software project (has at least one marker)."""
    if (path / "pyvenv.cfg").exists():
        return True
    all_markers = [m for markers in PROJECT_MARKERS.values() for m in markers]
    # Also treat dirs containing src/ or lib/ with code as projects
    has_marker = any((path / m).exists() for m in all_markers)
    has_git = (path / ".git").exists()
    if has_marker or has_git:
        return True
    # Check for C/C++ files
    try:
        for entry in path.iterdir():
            if entry.is_file() and entry.suffix.lower() in (".c", ".cpp", ".cc", ".h", ".hpp"):
                return True
    except (OSError, PermissionError):
        pass
    # Check for Java files
    try:
        for entry in path.iterdir():
            if entry.is_file() and entry.suffix.lower() in (".java", ".class"):
                return True
    except (OSError, PermissionError):
        pass
    # Check for Python files
    try:
        for entry in path.iterdir():
            if entry.is_file() and entry.suffix.lower() in (".py", ".ipynb"):
                return True
    except (OSError, PermissionError):
        pass
    return False


def discover_projects(root: Path, max_depth: int = 3) -> list[Path]:
    """Walk root up to max_depth, collecting project roots (don't recurse into them)."""
    projects: list[Path] = []
    visited: set[Path] = set()

    def _walk(current: Path, depth: int) -> None:
        if depth > max_depth or current in visited:
            return
        visited.add(current)

        if is_project_root(current):
            projects.append(current)
            return  # Don't recurse into a project

        try:
            for child in sorted(current.iterdir()):
                if child.is_dir() and not child.is_symlink() and not child.name.startswith("."):
                    _walk(child, depth + 1)
        except (PermissionError, OSError) as e:
            logger.warning("Cannot read %s: %s", current, e)

    _walk(root, 0)
    return projects


def run_scan(
    root_dir: str,
    recursive_depth: int = 3,
    classify_threshold_days: dict[str, int] | None = None,
    min_recoverable_mb: float = 0,
    project_types: list[str] | None = None,
) -> dict[str, Any]:
    thresholds = classify_threshold_days or {"dormant": 90, "archive_candidate": 365}
    root = Path(root_dir).expanduser().resolve()

    if not root.exists():
        return {"error": f"Root directory does not exist: {root}"}
    if not root.is_dir():
        return {"error": f"Not a directory: {root}"}

    logger.info("Scanning %s (depth=%d)", root, recursive_depth)
    project_paths = discover_projects(root, recursive_depth)
    logger.info("Found %d candidate projects", len(project_paths))

    projects = []
    errors = []
    for p in project_paths:
        try:
            proj = scan_project(p, thresholds)
            if project_types and proj["type"] not in project_types:
                continue
            if proj["recoverable_mb"] < min_recoverable_mb:
                continue
            projects.append(proj)
        except Exception as exc:
            logger.exception("Error scanning %s", p)
            errors.append({"path": str(p), "error": str(exc)})

    total_size = sum(p["total_size_mb"] for p in projects)
    total_recoverable = sum(p["recoverable_mb"] for p in projects)

    classification_counts = {"active": 0, "dormant": 0, "archive_candidate": 0}
    for p in projects:
        classification_counts[p["classification"]] = classification_counts.get(p["classification"], 0) + 1

    return {
        "root_dir": str(root),
        "scanned_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total_projects": len(projects),
            "total_size_mb": round(total_size, 2),
            "total_size_gb": round(total_size / 1024, 3),
            "recoverable_mb": round(total_recoverable, 2),
            "recoverable_gb": round(total_recoverable / 1024, 3),
            "by_classification": classification_counts,
            "by_type": _count_types(projects),
        },
        "projects": sorted(projects, key=lambda x: x["recoverable_mb"], reverse=True),
        "errors": errors,
    }


def _count_types(projects: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for p in projects:
        t = p["type"]
        counts[t] = counts.get(t, 0) + 1
    return counts


# ─── CLI entry point ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    parser = argparse.ArgumentParser(description="Scan projects directory")
    parser.add_argument("root_dir", help="Root directory to scan")
    parser.add_argument("--depth", type=int, default=3, help="Max recursion depth")
    parser.add_argument("--dormant-days", type=int, default=90)
    parser.add_argument("--archive-days", type=int, default=365)
    parser.add_argument("--min-mb", type=float, default=0, help="Min recoverable MB filter")
    parser.add_argument("--types", nargs="*", help="Filter by project types")
    args = parser.parse_args()

    result = run_scan(
        root_dir=args.root_dir,
        recursive_depth=args.depth,
        classify_threshold_days={"dormant": args.dormant_days, "archive_candidate": args.archive_days},
        min_recoverable_mb=args.min_mb,
        project_types=args.types,
    )
    print(json.dumps(result, indent=2))