# Agent teams (2D design and 3D booth)

Two teams of AI assistants for event design work, run from a dashboard on your own PC.

- **2D Agent Team**: Affinity artwork, editable SVGs, sponsor logo filing, logo checklists in Excel, logo layouts, concept images.
- **3D Agent Team**: exhibition booths, from brief and references through mood pictures, a SketchUp model ready for V-Ray, to AutoCAD drawings.
- **Logo Agent**: the Logo Layout Tool used by the 2D team's Logo Agent.

**How to use the teams:** read the user guide online at https://ninawntung.github.io/agent-teams/ (or open `USER-GUIDE.html` from the download).

© ninawntung. All rights reserved. You may read this repository; no licence is granted to copy or reuse it.

It contains no client files, logs or passwords. When you use the teams, your own client work stays on your PC: never commit `Requests/`, `Logs/`, `Live/` or client project folders.

---

## One-time setup

1. **Get the files.** Download this repository and put it at `Desktop\agent-teams` (the folder must have exactly that name and place).
2. **Install the apps** (each with your own account or licence):

   | App | Needed for |
   |---|---|
   | Claude desktop app (Code tab) | Both teams |
   | Codex (ChatGPT) | Picture-making agents (2D Image Generator, 3D Mood Image Generator) |
   | Python 3.11 or newer, from python.org. Tick **Add Python to PATH** | Both dashboards |
   | Node.js LTS, from nodejs.org | The Logo Layout Tool |
   | Affinity, with the **Affinity** connection turned on in Claude | 2D Affinity Designer |
   | SketchUp 2026 + V-Ray, plus the SketchUp **MCP Server** extension | 3D SketchUp agents |
   | AutoCAD (full, not LT) + OmniBridge (`omnibridge.exe` in `%USERPROFILE%\.local\bin`) | 3D AutoCAD Drafter |

3. **Get the shared skills.** Ask Nina for:
   - access to the OneDrive folder `R&D\AI Agent\Agent v01\02 Shared Skills`; make sure it syncs to your PC.
   - the Claude skills folder; copy it into `%USERPROFILE%\.claude\skills\`.
   - the `sketchup_bridge` folder; copy it into `%USERPROFILE%\.claude\mcp\` (3D only).
4. **Double-click `Setup.cmd`** in this folder. It writes your Windows user name into the team files, installs the Python packages, and prepares the Logo Tool.
5. **Open a dashboard:** double-click `Open Dashboard.cmd` inside `2D Agent Team` or `3D Agent Team`.
6. **Test:** choose **Consultant** and ask "Which agents are in this team?"

## What is not in this repository

Client projects, past requests, logs, live status, saved sessions, backups, the 3D booth reference library, Human Scale figures and course material. Each person's work records are created on their own PC and are ignored by git (see `.gitignore`).

## Troubleshooting

| Problem | Fix |
|---|---|
| Dashboard window closes at once / "python not found" | Reinstall Python with **Add Python to PATH**, then run `Setup.cmd` again. |
| Send does nothing | Tick **New window** and send again; finish any login or approval screen in the new window. |
| Affinity not connected | Open Affinity and the document; check the Affinity connection is on in Claude. |
| SketchUp step fails | In SketchUp: **Extensions > MCP Server > Start Server** (every time SketchUp opens). |
| AutoCAD step fails | Open full AutoCAD with a saved drawing; approve `omnibridge` when Claude asks. |
| No pictures made | Use the **Codex** engine for picture-making agents. |
| Logo Tool will not open | Run `Setup.cmd` again; it needs `Logo Agent\runtime\node.exe`. |
