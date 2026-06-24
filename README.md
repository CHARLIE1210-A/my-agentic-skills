# 🤖 Agentic Skills Library

Welcome to the centralized repository of custom agentic skills. These skills are specialized packages containing structured instructions (`SKILL.md`), helper scripts, and schemas designed to enhance the capabilities of AI coding agents (such as Claude Code, Cursor, and IDE assistants) inside your development workspace.

---

## ⚡ Unified Ecosystem Standard

This repository uses a standardized layout that makes it compatible with automated indexers and toolchains:

- **One-Click Installation**: Download specific skills instantly using the GitHub CLI via the `gh skill` extension.
- **Ecosystem Indexing**: Automatically discoverable and indexable by public registries like the **SkillsMP Marketplace** or **skills.sh** using the root [skills.json](file:///c:/Users/91789/Desktop/Dev/Agents/my-agentic-skills/skills.json) manifest.

---

## 📁 Centralized Skills Registry

| Skill Name | Target Path | Key Functionality | Core Dependencies | One-Click Install Command |
| :--- | :--- | :--- | :--- | :--- |
| **Project Cleanup** | [project-repository-cleanup](file:///c:/Users/91789/Desktop/Dev/Agents/my-agentic-skills/skills/project-repository-cleanup) | Scans workspace directories to find development projects (Node.js, Python, Flutter, Maven, etc.), runs size analyses, classifications, and cleans or archives old/dormant build environments. | Python 3.8+ | `gh skill install <username>/my-agentic-skills project-cleanup` |
| **Windows File Organizer** | [windows-file-organizer](file:///c:/Users/91789/Desktop/Dev/Agents/my-agentic-skills/skills/windows-file-organizer) | Scans, classifies, plans, and organizes messy Windows directories using the filesystem MCP integration, creating rollback logs and requiring user confirmation before execution. | MCP: `filesystem` | `gh skill install <username>/my-agentic-skills windows-file-organizer` |

---

## 📥 Installation Methods

Ensure you replace `<username>` in the commands below with your actual GitHub username once this repository is published.

### Method 1: GitHub CLI Installation (Recommended)
You can install individual skills directly into your agent host using the GitHub CLI:

```bash
# Install the Project Cleanup skill
gh skill install <username>/my-agentic-skills project-cleanup

# Install the Windows File Organizer skill
gh skill install <username>/my-agentic-skills windows-file-organizer
```

### Method 2: Ecosystem Package Managers
If you are using the open agent skills ecosystem, you can add them to your local project:

```bash
npx skills add <username>/my-agentic-skills/<skill-name>
```

### Method 3: Manual Installation
Copy the target skill directory into your agent's local skills directory:

1. Copy the folder (e.g., `skills/windows-file-organizer`) containing its [SKILL.md](file:///c:/Users/91789/Desktop/Dev/Agents/my-agentic-skills/skills/windows-file-organizer/SKILL.md).
2. Paste it into your agent host's configured skills directory (typically `.claude/skills/`, `.agents/skills/`, or the path specified by your agent).

---

## 🔧 Repository Structure

```text
my-agentic-skills/
├── skills.json             # Root registry manifest (indexes all skills & metadata)
├── README.md               # Centralized dashboard
└── skills/                 # Skills container directory
    ├── project-repository-cleanup/
    │   ├── SKILL.md        # Instructions for the AI agent
    │   ├── pyproject.toml  # Python project file
    │   ├── scripts/        # Execution scripts (scanner, planner, executor)
    │   └── references/     # JSON schemas and heuristic documents
    └── windows-file-organizer/
        ├── SKILL.md        # Instructions for the AI agent
        └── references/     # Extension-to-category mapping document
```

---

## 🛠️ Adding New Skills (For Contributors)

To contribute or add a new skill to this library, follow these standard steps:

1. **Create a Skill Directory**:
   Create a new subfolder under `skills/` named with kebab-case (e.g., `skills/my-new-skill`).

2. **Add a SKILL.md**:
   Every skill folder must contain a [SKILL.md](file:///c:/Users/91789/Desktop/Dev/Agents/my-agentic-skills/skills/project-repository-cleanup/SKILL.md) as its primary entry point. The file must start with a YAML frontmatter:
   ```yaml
   ---
   name: my-new-skill
   description: Briefly describe the skill and its trigger phrases.
   compatibility:
     required_mcp: (e.g., filesystem, notion-mcp-server) # If any
   ---
   ```

3. **Register in skills.json**:
   Add your new skill configuration into the `skills` array inside [skills.json](file:///c:/Users/91789/Desktop/Dev/Agents/my-agentic-skills/skills.json):
   ```json
   {
     "name": "my-new-skill",
     "displayName": "My New Skill",
     "description": "Short description of the new skill functionality...",
     "path": "skills/my-new-skill",
     "entrypoint": "SKILL.md",
     "dependencies": {},
     "tags": ["tag1", "tag2"]
   }
   ```
4. **Push Changes**:
   Commit and push your changes to GitHub to make the new skill instantly available for install.
