#!/usr/bin/env python3
"""
requirements_gen.py — Project Cleanup Skill
Analyzes Python source code imports and generates:
  - requirements.txt (pinned where possible via pip index)
  - pyproject.toml (minimal PEP 621 format)
  - uv.lock hints
"""

from __future__ import annotations

import ast
import json
import logging
import re
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

logger = logging.getLogger("project-cleanup.requirements_gen")

# ─── Standard library modules (Python 3.x) ───────────────────────────────────
# Used to filter out stdlib imports from the dependency list.
STDLIB_MODULES: set[str] = {
    "abc", "argparse", "ast", "asyncio", "base64", "builtins", "collections",
    "concurrent", "contextlib", "copy", "csv", "dataclasses", "datetime",
    "decimal", "difflib", "email", "enum", "functools", "glob", "gzip",
    "hashlib", "hmac", "html", "http", "importlib", "inspect", "io",
    "itertools", "json", "logging", "math", "multiprocessing", "operator",
    "os", "pathlib", "pickle", "platform", "pprint", "queue", "random",
    "re", "shutil", "signal", "socket", "sqlite3", "ssl", "stat", "string",
    "struct", "subprocess", "sys", "tarfile", "tempfile", "textwrap",
    "threading", "time", "traceback", "typing", "unittest", "urllib",
    "uuid", "warnings", "weakref", "xml", "zipfile", "zlib",
    # common 3.x additions
    "tomllib", "tomlib", "importlib_metadata", "zoneinfo",
    # test / dev builtins sometimes seen
    "__future__", "_thread", "atexit", "bdb", "binascii", "calendar",
    "cmath", "code", "codecs", "cProfile", "crypt", "curses", "dis",
    "doctest", "fileinput", "fnmatch", "fractions", "ftplib", "gc",
    "getopt", "getpass", "gettext", "grp", "heapq", "idlelib", "imaplib",
    "keyword", "lib2to3", "linecache", "locale", "lzma", "mailbox",
    "marshal", "mimetypes", "mmap", "modulefinder", "netrc", "nis",
    "numbers", "optparse", "parser", "pdb", "pickletools", "pipes",
    "pkgutil", "poplib", "posix", "posixpath", "profile", "pstats", "pty",
    "pwd", "pyclbr", "pydoc", "readline", "resource", "rlcompleter",
    "runpy", "sched", "secrets", "selectors", "shelve", "site", "smtpd",
    "smtplib", "sndhdr", "socketserver", "spwd", "statistics", "sunau",
    "symtable", "sysconfig", "syslog", "tabnanny", "telnetlib", "termios",
    "test", "token", "tokenize", "trace", "tracemalloc", "tty", "turtle",
    "turtledemo", "types", "unicodedata", "uu", "venv", "wave", "wsgiref",
    "xdrlib", "xmlrpc",
}

# Known top-level import names → PyPI package name (when they differ)
IMPORT_TO_PACKAGE: dict[str, str] = {
    "cv2": "opencv-python",
    "PIL": "Pillow",
    "sklearn": "scikit-learn",
    "skimage": "scikit-image",
    "bs4": "beautifulsoup4",
    "dateutil": "python-dateutil",
    "dotenv": "python-dotenv",
    "yaml": "PyYAML",
    "toml": "toml",
    "tomli": "tomli",
    "attr": "attrs",
    "usaddress": "usaddress",
    "Crypto": "pycryptodome",
    "gi": "PyGObject",
    "gtk": "PyGObject",
    "wx": "wxPython",
    "xlrd": "xlrd",
    "xlwt": "xlwt",
    "openpyxl": "openpyxl",
    "docx": "python-docx",
    "pptx": "python-pptx",
    "magic": "python-magic",
    "jose": "python-jose",
    "stripe": "stripe",
    "twilio": "twilio",
    "sendgrid": "sendgrid",
    "boto3": "boto3",
    "botocore": "botocore",
    "google": "google-cloud",
    "azure": "azure",
    "anthropic": "anthropic",
    "openai": "openai",
    "langchain": "langchain",
    "transformers": "transformers",
    "torch": "torch",
    "tensorflow": "tensorflow",
    "tf": "tensorflow",
    "keras": "keras",
    "jax": "jax",
    "flax": "flax",
    "diffusers": "diffusers",
    "pydantic": "pydantic",
    "fastapi": "fastapi",
    "starlette": "starlette",
    "uvicorn": "uvicorn",
    "flask": "Flask",
    "django": "Django",
    "sqlalchemy": "SQLAlchemy",
    "alembic": "alembic",
    "celery": "celery",
    "redis": "redis",
    "pymongo": "pymongo",
    "motor": "motor",
    "aiohttp": "aiohttp",
    "httpx": "httpx",
    "requests": "requests",
    "pytest": "pytest",
    "click": "click",
    "typer": "typer",
    "rich": "rich",
    "loguru": "loguru",
    "tqdm": "tqdm",
    "numpy": "numpy",
    "pandas": "pandas",
    "scipy": "scipy",
    "matplotlib": "matplotlib",
    "seaborn": "seaborn",
    "plotly": "plotly",
    "streamlit": "streamlit",
    "gradio": "gradio",
}


def extract_imports_from_file(filepath: Path) -> set[str]:
    """Parse a .py file and return all top-level imported module names."""
    imports: set[str] = set()
    try:
        source = filepath.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source, filename=str(filepath))
    except SyntaxError:
        logger.warning("Syntax error in %s — skipping", filepath)
        return imports
    except OSError:
        return imports

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.level == 0:
                imports.add(node.module.split(".")[0])
    return imports


def collect_all_imports(project_dir: Path) -> set[str]:
    """Collect all unique top-level imports from all .py files in a project."""
    all_imports: set[str] = set()
    py_files = list(project_dir.rglob("*.py"))

    # Exclude virtual environments and caches
    skip_dirs = {".venv", "venv", "env", "__pycache__", ".mypy_cache", ".pytest_cache"}
    py_files = [
        f for f in py_files
        if not any(part in skip_dirs for part in f.relative_to(project_dir).parts)
    ]

    for f in py_files:
        all_imports |= extract_imports_from_file(f)

    return all_imports


def filter_third_party(imports: set[str]) -> list[str]:
    """Remove stdlib and return sorted third-party package names."""
    third_party = sorted(
        IMPORT_TO_PACKAGE.get(imp, imp)
        for imp in imports
        if imp not in STDLIB_MODULES and not imp.startswith("_")
    )
    # deduplicate while preserving sort order
    seen: set[str] = set()
    result = []
    for pkg in third_party:
        if pkg not in seen:
            seen.add(pkg)
            result.append(pkg)
    return result


_VERSION_CACHE: dict[str, str | None] = {}


def try_get_latest_version(package: str) -> str | None:
    """Query PyPI JSON API for the latest version of a package with local cache."""
    if package in _VERSION_CACHE:
        return _VERSION_CACHE[package]

    url = f"https://pypi.org/pypi/{package}/json"
    version = None
    try:
        req = urllib.request.Request(
            url, 
            headers={"User-Agent": "project-cleanup-skill/1.0"}
        )
        with urllib.request.urlopen(req, timeout=3) as response:
            data = json.loads(response.read().decode())
            version = data.get("info", {}).get("version")
    except Exception:
        # Fallback to subprocess pip only when API fails (offline / proxy)
        try:
            result = subprocess.run(
                ["pip", "index", "versions", package],
                capture_output=True, text=True, timeout=3,
            )
            m = re.search(r"LATEST:\s*([\d.]+)", result.stdout)
            if m:
                version = m.group(1)
        except Exception:
            pass

    _VERSION_CACHE[package] = version
    return version


def generate_requirements_txt(packages: list[str], pin_versions: bool = False) -> str:
    lines = ["# requirements.txt — auto-generated by Project Cleanup Skill", "# Verify and test before use in production.", ""]
    for pkg in packages:
        if pin_versions:
            ver = try_get_latest_version(pkg)
            lines.append(f"{pkg}>={ver}" if ver else pkg)
        else:
            lines.append(pkg)
    return "\n".join(lines) + "\n"


def generate_pyproject_toml(project_dir: Path, packages: list[str]) -> str:
    name = project_dir.name.replace(" ", "-").lower()
    deps = json.dumps(packages, indent=4).replace("[", "[\n    ").strip()
    return f"""[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "{name}"
version = "0.1.0"
description = "Auto-generated by Project Cleanup Skill — update as needed."
readme = "README.md"
requires-python = ">=3.9"
dependencies = {deps}

[tool.hatch.build.targets.wheel]
packages = ["{name.replace('-', '_')}"]
"""


def generate_for_project(
    project_dir: Path,
    pin_versions: bool = False,
    write_files: bool = True,
) -> dict[str, Any]:
    """Analyze imports and optionally write requirements.txt / pyproject.toml."""
    imports = collect_all_imports(project_dir)
    packages = filter_third_party(imports)

    result: dict[str, Any] = {
        "project": project_dir.name,
        "path": str(project_dir),
        "detected_imports": sorted(imports),
        "third_party_packages": packages,
        "files_written": [],
        "warnings": [],
    }

    req_path = project_dir / "requirements.txt"
    ppt_path = project_dir / "pyproject.toml"

    req_content = generate_requirements_txt(packages, pin_versions)
    ppt_content = generate_pyproject_toml(project_dir, packages)

    if write_files:
        if not req_path.exists():
            req_path.write_text(req_content)
            result["files_written"].append("requirements.txt")
        else:
            result["warnings"].append("requirements.txt already exists — not overwritten.")

        if not ppt_path.exists():
            ppt_path.write_text(ppt_content)
            result["files_written"].append("pyproject.toml")
        else:
            result["warnings"].append("pyproject.toml already exists — not overwritten.")
    else:
        result["requirements_txt_preview"] = req_content
        result["pyproject_toml_preview"] = ppt_content

    if not packages:
        result["warnings"].append(
            "No third-party packages detected. Project may use only stdlib, "
            "or .py files could not be parsed."
        )

    return result


# ─── CLI entry point ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    parser = argparse.ArgumentParser(description="Generate Python dependency files")
    parser.add_argument("project_dir", help="Path to Python project")
    parser.add_argument("--pin", action="store_true", help="Pin to latest versions from PyPI")
    parser.add_argument("--dry-run", action="store_true", help="Preview only, do not write files")
    args = parser.parse_args()

    result = generate_for_project(
        project_dir=Path(args.project_dir),
        pin_versions=args.pin,
        write_files=not args.dry_run,
    )
    print(json.dumps(result, indent=2))