# Project JSON Schema

Each entry in `scan_result.projects[]` follows this structure:

```json
{
  "name": "my-cool-app",
  "path": "/home/user/projects/my-cool-app",
  "type": "python | nodejs | nextjs | react | java_maven | java_gradle | flutter | rust | go | ruby | php | unknown",
  "classification": "active | dormant | archive_candidate",
  "last_modified": "2023-09-14T08:32:01+00:00",
  "total_size_mb": 1240.5,
  "recoverable_mb": 850.2,

  "cleanable": {
    "by_category": {
      "python_env": 820.1,
      "python_cache": 12.5,
      "node_deps": 0,
      "build": 17.6,
      "temp": 0
    },
    "total_recoverable_mb": 850.2,
    "removable_paths": [
      {
        "path": ".venv",
        "abs_path": "/home/user/projects/my-cool-app/.venv",
        "category": "python_env",
        "size_mb": 820.1
      }
    ]
  },

  "large_files": [
    {
      "path": "models/llama-7b.bin",
      "size_mb": 13000,
      "type": "bin"
    }
  ],

  "python_info": {
    "has_requirements_txt": false,
    "has_pyproject_toml": true,
    "has_pipfile": false,
    "has_uv_lock": false,
    "has_setup_py": false
  },

  "node_info": {
    "has_package_json": true,
    "has_package_lock": true,
    "has_yarn_lock": false,
    "has_pnpm_lock": false,
    "name": "my-cool-app",
    "version": "1.0.0",
    "scripts": ["dev", "build", "start", "lint"],
    "dep_count": 42
  }
}
```

## Field Descriptions

| Field | Description |
|---|---|
| `name` | Directory basename |
| `path` | Absolute path |
| `type` | Detected project technology |
| `classification` | Activity classification based on last_modified date |
| `last_modified` | ISO-8601 timestamp of most recently changed source file (excludes cleanable dirs) |
| `total_size_mb` | Full directory size including all artifacts |
| `recoverable_mb` | Disk space that would be freed by running the cleanup plan |
| `cleanable.by_category` | Size breakdown by artifact category (MB) |
| `cleanable.removable_paths` | List of directories/files eligible for removal |
| `large_files` | Files >50 MB with known "large file" extensions (models, datasets, videos, archives) |
| `python_info` | Present only for `type == "python"` — tracks which metadata files exist |
| `node_info` | Present only for `type in [nodejs, nextjs, react]` — package.json details |