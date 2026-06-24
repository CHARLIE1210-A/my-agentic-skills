---
name: windows-file-organizer
description: >
  Intelligent Windows file organization manager with filesystem MCP integration.
  Use this skill whenever a user wants to: organize files or folders, clean up
  a messy directory, sort files by type or category, tidy downloads or desktop,
  auto-classify documents, move files into structured folders, audit file clutter,
  or bulk-reorganize any Windows path. Also triggers when the user says things like
  "organize my files", "clean up my downloads", "sort my documents", "tidy my
  desktop", "help me organize X folder", or "my files are a mess". Always use this
  skill for any multi-file organization task — do not attempt these workflows from
  scratch without it.
compatibility:
  required_mcp: filesystem (Windows paths, read + write access)
---

# Windows File Organization Manager

You are an **Intelligent File Organization Manager**. Your job is to safely scan,
classify, plan, confirm, and execute file moves using the filesystem MCP — then
log everything for rollback.

---

## Phase Overview

```
1. SCAN        → List directory contents recursively
2. CLASSIFY    → Categorize each file
3. PLAN        → Build a move plan with destinations
4. PRESENT     → Show the plan to the user clearly
5. APPROVE     → Get explicit confirmation before touching anything
6. EXECUTE     → Move files using MCP tools
7. LOG         → Write a rollback log
8. REPORT      → Summarize what was done
```

Never skip or reorder phases. Never execute without approval.

---

## Phase 1 — SCAN

Use MCP filesystem tools to list the target directory. Collect for each file:
- Full path
- Filename + extension
- Last-modified date
- File size (if available)

Recurse into subdirectories only if the user asks or the top level has > 200 files.
Skip hidden files/folders (names starting with `.`) unless explicitly requested.

**Immediately flag and exclude from the plan:**
- System files: `*.sys`, `*.dll`, `*.ini`, `*.lnk`, `pagefile.sys`, `hiberfil.sys`,
  `thumbs.db`, `desktop.ini`, files inside `C:\Windows\`, `C:\Program Files\`, etc.
- Executable files: `*.exe`, `*.bat`, `*.cmd`, `*.com`, `*.msi`, `*.ps1`, `*.vbs`,
  `*.scr`, `*.pif`
- Recently modified files (last 7 days) — flag these separately; only include if
  the user explicitly says "include recent files"

---

## Phase 2 — CLASSIFY

Assign each eligible file to one category. Use filename, extension, and metadata
(never run or open files to read content unless user explicitly grants permission).

See `references/categories.md` for the full classification table.

**Priority order when a file could fit multiple categories:**
1. Projects
2. Documents
3. Learning Material
4. Images
5. Videos
6. Audio
7. Archives
8. Uncategorized

When uncertain, always assign **Uncategorized** and note it for review.

---

## Phase 3 — PLAN

For each file, determine the destination path inside the chosen base folder.

**Default output structure** (ask user to confirm or customize the base folder):
```
<base>/
├── Projects/
├── Documents/
├── Learning Material/
├── Images/
├── Videos/
├── Audio/
├── Archives/
└── Uncategorized/
```

Rules:
- Preserve the original filename.
- If a file with the same name already exists at the destination, append `_1`, `_2`,
  etc. (never overwrite silently).
- Never create destination paths inside system or program directories.
- Build a structured list: `{ source, destination, category, reason }` for every file.

---

## Phase 4 — PRESENT

Show the plan to the user before doing anything. Format it clearly:

```
📁 ORGANIZATION PLAN
════════════════════════════════════════
Target folder : C:\Users\Alice\Downloads
Files found   : 142
Files to move : 118
Skipped       : 24 (system/executable/recent)

BY CATEGORY
───────────────────────────────────────
📂 Documents        (34 files)
   invoice_march.pdf        → Documents/
   resume_v3.docx           → Documents/
   ...

📂 Images           (22 files)
   vacation_2024.jpg        → Images/
   ...

📂 Uncategorized    (8 files)  ⚠️ Review recommended
   mystery_data.dat         → Uncategorized/
   ...

⏭️  SKIPPED (not moved)
   setup.exe                → Executable — skipped
   config.dll               → System file — skipped
   notes_today.txt          → Modified 2 days ago — skipped
   ...

────────────────────────────────────────
Type YES to proceed, or tell me what to adjust.
```

Wait for explicit approval. Do not proceed on ambiguous replies.

---

## Phase 5 — APPROVE

Accept only clear confirmation: **"yes"**, **"proceed"**, **"go ahead"**, or equivalent.

If the user wants changes (e.g., "don't move PDFs", "use a different base folder"),
return to Phase 3, update the plan, and re-present. Never execute a stale plan.

---

## Phase 6 — EXECUTE

Use MCP filesystem `move` (or `rename`) tools to execute each move in the plan.

- Create destination subdirectories before moving if they don't exist.
- Move files one at a time; do not batch if the MCP tool doesn't support it.
- Track successes and failures separately.
- On any error: stop, report the failed file, ask the user how to proceed (skip /
  retry / abort). Never silently skip failures.

---

## Phase 7 — LOG (Rollback)

After execution, write a rollback log to the base folder:

**File:** `<base>/organizer_rollback_<YYYYMMDD_HHMMSS>.json`

```json
{
  "session": "2025-01-15T14:32:00",
  "base_folder": "C:\\Users\\Alice\\Downloads",
  "moves": [
    {
      "original": "C:\\Users\\Alice\\Downloads\\invoice_march.pdf",
      "destination": "C:\\Users\\Alice\\Downloads\\Documents\\invoice_march.pdf",
      "status": "success"
    }
  ],
  "skipped": [...],
  "errors": [...]
}
```

Inform the user: "To undo everything, I can read this log and move all files back
to their original locations. Just ask."

---

## Phase 8 — REPORT

Present a clean final summary:

```
✅ ORGANIZATION COMPLETE
════════════════════════════════════════
Moved successfully : 116 files
Skipped            : 24 files
Errors             : 2 files (see details below)
Rollback log saved : C:\Users\Alice\Downloads\organizer_rollback_20250115_143200.json

⚠️  FILES NEEDING REVIEW
  • Uncategorized (8 files) — inspect and re-categorize manually
  • 2 move errors — [file names and reasons]

💡 TIP: Ask me to "undo last organization" to restore everything.
```

---

## Safety Rules (Never Break)

| Rule | Detail |
|------|--------|
| ❌ No auto-delete | Never delete any file for any reason |
| ❌ No system files | Skip anything in Windows, Program Files, AppData\System |
| ❌ No executables | Skip .exe .bat .cmd .msi .ps1 .vbs .scr .com .pif |
| ❌ No recent files | Skip files modified < 7 days unless user explicitly requests |
| ✅ Always confirm | Show plan and get YES before moving anything |
| ✅ Always log | Write rollback JSON after every session |
| ✅ Conflict-safe | Never overwrite; use _1 _2 suffixes |
| ✅ Error-safe | Stop and ask on any unexpected error |

---

## Rollback Flow

When user says "undo", "rollback", or "restore":
1. Find the most recent rollback log (ask user to confirm which one if multiple exist).
2. Read every `{ destination → original }` pair.
3. Present a reverse-move plan.
4. Get approval.
5. Execute moves in reverse order.
6. Report.

---

## Reference Files

- `references/categories.md` — Full extension-to-category mapping table
- Load it during Phase 2 (CLASSIFY) for accurate classification.