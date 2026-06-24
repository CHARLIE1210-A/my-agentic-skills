# Cleanup Plan Action Schema

Each entry in `cleanup_plan.actions[]` follows this structure:

```json
{
  "project_name": "my-cool-app",
  "project_path": "/home/user/projects/my-cool-app",
  "project_type": "python",
  "classification": "dormant",
  "estimated_recovery_mb": 850.2,
  "steps": [
    {
      "step": "generate_python_metadata",
      "description": "Generate missing Python metadata: requirements.txt",
      "files_to_generate": ["requirements.txt"]
    },
    {
      "step": "archive_project",
      "description": "Create compressed archive: my-cool-app_20240601.tar.gz",
      "archive_name": "my-cool-app_20240601.tar.gz",
      "note": "Archive will be verified before deletion proceeds."
    },
    {
      "step": "delete_path",
      "description": "Remove .venv (python_env, 820.1 MB)",
      "path": ".venv",
      "abs_path": "/home/user/projects/my-cool-app/.venv",
      "category": "python_env",
      "size_mb": 820.1
    },
    {
      "step": "review_large_files",
      "description": "Found 1 large file(s) totalling 13000.0 MB — review manually.",
      "large_files": [...],
      "action": "manual_review"
    },
    {
      "step": "generate_recovery_report",
      "description": "Write recovery report documenting how to recreate environments."
    }
  ]
}
```

## Step Types

| `step` | When generated | Effect |
|---|---|---|
| `generate_python_metadata` | Python project missing requirements.txt or pyproject.toml | Calls `scripts/requirements_gen.py` |
| `archive_project` | `archive_before_delete: true` in config | Creates `.tar.gz`; verifies checksum before deleting |
| `delete_path` | Any cleanable directory/file found | Removes directory after safety checks |
| `review_large_files` | Large files (>50 MB) found outside cleanable dirs | Flags for manual review — **never auto-deletes** |
| `generate_recovery_report` | Always last step per project | Writes `CLEANUP_RECOVERY_<timestamp>.json` |

## Plan-Level Fields

| Field | Type | Description |
|---|---|---|
| `plan_generated_at` | ISO-8601 | When the plan was created |
| `dry_run` | boolean | If true, no files are deleted |
| `archive_before_delete` | boolean | Whether projects are archived before cleanup |
| `total_projects_targeted` | integer | Count of projects with cleanup actions |
| `total_estimated_recovery_mb` | float | Total space to be freed (MB) |
| `total_estimated_recovery_gb` | float | Same in GB |
| `requires_approval` | boolean | Always true — human must approve |
| `warnings` | string[] | Dry-run notices, safety warnings |
| `actions` | Action[] | Per-project action lists |