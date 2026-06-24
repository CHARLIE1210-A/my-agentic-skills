# Project Detection Heuristics

## Detection Priority Order

Projects are typed in this order (first match wins):

| Priority | Type | Marker Files |
|---|---|---|
| 1 | `nextjs` | `next.config.js`, `next.config.mjs`, `next.config.ts` |
| 2 | `flutter` | `pubspec.yaml` |
| 3 | `java_maven` | `pom.xml` |
| 4 | `java_gradle` | `build.gradle`, `build.gradle.kts` |
| 5 | `rust` | `Cargo.toml` |
| 6 | `go` | `go.mod` |
| 7 | `ruby` | `Gemfile` |
| 8 | `php` | `composer.json` |
| 9 | `nodejs` | `package.json` (only if no nextjs marker) |
| 10 | `react` | `src/App.jsx`, `src/App.tsx`, `src/App.js` |
| 11 | `python` | `pyproject.toml`, `setup.py`, `setup.cfg`, `requirements.txt`, `Pipfile` |
| 12 | `unknown` | `.git` present, or any directory under scan root |

## Project Root Discovery

A directory is treated as a project root if:
- It contains at least one of the marker files above, OR
- It contains a `.git` directory

Once a project root is found, the scanner does **not** recurse into it (avoids double-counting monorepo sub-packages).

## Classification Logic

```
days_since_last_source_change = (now - last_modified_of_non_artifact_files).days

if days_since_last_source_change >= archive_candidate_threshold:
    classification = "archive_candidate"   # default: 365 days
elif days_since_last_source_change >= dormant_threshold:
    classification = "dormant"             # default: 90 days
else:
    classification = "active"
```

`last_modified` is computed by walking the project directory and ignoring files inside:
`.venv`, `venv`, `env`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `node_modules`,
`build`, `dist`, `.next`, `out`, `target`, `.gradle`, `.dart_tool`, `tmp`, `temp`

## Large File Detection

A file is flagged as "large" if:
- Its size >= 50 MB (configurable), AND
- Its extension is in the known large-file set:

| Category | Extensions |
|---|---|
| ML models | `.pth`, `.ckpt`, `.h5`, `.pb`, `.bin`, `.safetensors` |
| Serialized data | `.pkl`, `.joblib` |
| Video | `.mp4`, `.avi`, `.mkv`, `.mov` |
| Archives | `.zip`, `.tar`, `.gz`, `.bz2`, `.7z` |
| Datasets | `.csv`, `.parquet`, `.feather`, `.hdf5` |

Large files are **always flagged for manual review** and are never automatically deleted.