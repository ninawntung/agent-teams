# Start using your Astra team
Open this team folder as a local project in Codex or Claude. Start a new chat inside that project. Attach your material or give its local path, then describe the result. The team selects the role and tells you which skill it is using.

| Job | Try this |
|---|---|
| Affinity Designer | Separate this concept into background, portrait, logo and headline. Assemble and save the layered native .af with editable headline text. |
| Affinity revision | Use the current banner master, move the date below the title and save a small review PDF. |
| SVG Designer | Rebuild this concept as an editable SVG. Keep the photo and make the lettering and shapes editable. |
| Excel Records | For Project Harbour, use this workbook as my checklist. Update the existing rows from these notes. |
| Logo Filing | File these logos for Project Harbour and save verified evidence for Excel Records. |
| Logo Agent | Use my Logo Layout Tool to adjust logo sizes, spacing and category order, or update its HTML features. |
| Agent Upgrade | Update agent roles and tool policies, or audit and organize a named folder and remove verified redundant copies. |
| Consultant | Which agents used the most tokens and time this week? What did Excel Records do on Project Harbour, and is anything still open? |
| Image Generator | Read the project folder and generate three distinct concept images by default using its approved style and confirmed information; follow an explicitly requested count. |

## Team Coordinator, live board and workflows (2026-12-03)

The dashboard now works like the 3D team's. Choose **Team Coordinator** and tick **New window** to run the agents together. Each Coordinator window gets the next free number in its title (Team Coordinator 01, 02 …), so you can run several tasks at once. The **Live team board** at the top shows each Coordinator with its workflow steps, and every agent card says which Coordinator it is working for.

The Coordinator box has two optional checkboxes (tick one):
- **Image separation task**: Image Generator makes 3 options. You pick one, or ask for more. You then choose Affinity Designer (layered .af + location.json) or SVG Designer. Info Provider briefs the logos, fonts, text sizes and wording before separation. Text stays editable. If no font is recorded, you are asked for it.
- **Logo update task**: Excel Records reads your checklist and any new Excel sheet, updates the sequence and status, and lists the filing changes. Logo Filing files the SVG logos in class and sequence order. Excel Records then updates the statuses. Next you are asked whether you need a new logo output. If yes, give the total size, the categories to include and how many logos per row for each category. Logo Agent pops up the Logo Tool HTML and adjusts it live, then tells you it is ready for your final check. If no checklist is recorded, you are asked for one.

**Info Provider** (new) keeps each project's standards (logos, fonts, text sizes, wording, colours) in a folder called **Information** inside your Project folder, e.g. `C:\Clients\Harbour\Information\`. It is the only agent that saves there. Open `Project Standards.md` to read them. To add or change anything, select Info Provider and tell it, or attach the file (brand guide, font, text document); it saves the file in `Information\Sources` or `Information\Fonts`. You do not need to give a separate path: the Project field is enough.

The bottom of the page shows **時間與訂閱額度百分比** (time and subscription allowance per task, same as the 3D team) and **Token records** (token share and time per agent).

For your first checklist job, provide the workbook path once or let the team ask for it. Identify the client project if you have several. Subsequent chats can reuse the saved project binding in your supplied Project folder. To switch, say “Use this new workbook as the checklist for Project Harbour.”

Native Affinity saves require an accessible Affinity integration in the session that edits the document. If your connection is available only in Claude, the team can prepare the layer package and give you a handoff for the connected session. Artwork awaits your visual review.

In the dashboard, enter an optional **Project** folder to supply project information and references, and **Save in** to choose the output folder. Use absolute Windows folder paths. Project must already exist; Save in may name a new output folder. Leave them blank to use established project destinations or the saved request folder. These fields do not switch your active checklist. Reopen the dashboard after an update to load the new roles and fields.

Selecting an agent keeps that conversation within its listed role and tool purposes, including follow-up answers. Select Excel Records separately after Logo Filing for checklist writes. Agent Upgrade handles team changes and requested filing maintenance; no automatic schedule is configured. Tool boundaries are instructions; host tool visibility is not changed by the dashboard.

All eight agents use **GPT-6.1-Sol** with **medium** reasoning when launched with Codex, configured in `.codex/config.toml`. Dashboard launches use **Approve for me** (`--approve-for-me`), which routes approval requests through automatic review with the workspace-write sandbox. Start a new agent window to apply these defaults. The Claude engine retains its separate model and permission settings.

**Logo Agent** now owns the simpler, approved handover workflow: one **Open Logo Tool** launcher opens the existing HTML, while scripts handle agent adjustments behind the scenes. The user should not need terminal commands, MCP registration, browser extensions or manual connection setup. Any required local helper starts automatically. This supersedes the earlier MCP-first plan. Select Logo Agent, check **New Agent**, and send its prepared implementation prompt, which points to `.codex/logo-agent-service-spec.md`. The actual launcher, scripts and live HTML updates must still be built and tested in that role; configuration alone does not provide them. The recipient should keep using the familiar manual controls, and original assets/settings must be preserved. The agent must identify any runtime prerequisites not yet packaged or tested. Its Codex launcher retains GPT-6.1-Sol, medium reasoning, Approve for me and named-folder access. Logo Filing and Excel Records retain their responsibilities.

Use the **New Agent** checkbox to choose how **Send Instruction** works. Checked: sending opens a command window titled with the selected agent's name and delivers the instruction. Unchecked: sending continues in the **Current agent window**, without opening another window. Checking the box or selecting an agent does not open a window. After a successful send, the checkbox clears and that session becomes current for follow-ups. If no current window is available, check **New Agent**, then send. The window selector lets you choose between sessions of the same role and engine, remembered across dashboard restarts. Older windows without a dashboard session cannot be adopted. Keep one client project per session; start another for a different Project folder. Session records and instruction inboxes are kept locally in `.agent-sessions/`. Windows console support uses the installed `psutil` and `pywin32` packages. Instructions are queued into the selected console input; handle CLI login or approval screens in that window before sending follow-ups from the dashboard.

For one-time migration, retain any unsaved work in the old `file:///` page. Do not reload or close it automatically. After the new service is tested, save current settings before opening its local HTTP address. An existing file tab is not automatically connected by adding MCP. The older connected-browser method remains available only when explicitly requested; it is not required for the new architecture.

### Browser connection troubleshooting (legacy workflow)

Opening a `file:///.../logo-layout-tool.html` URL identifies the page but does not attach it to an agent. If Logo Agent reports that the browser access host is unavailable, check the installed Browser plugin's supported diagnostics before changing application code. On 2026-11-23, read-only checks outside the sandbox found Edge running, no ChatGPT extension in the checked Edge Default profile, and a missing shared native-host registration and manifest. The Browser plugin was enabled in Codex configuration, which did not establish a working browser connection.

For this missing-native-host state, the installed Browser troubleshooting guide requires reinstalling the Browser plugin through the ChatGPT plugin UI; do not manually construct its registry entries or native-host manifest. In the desktop app, open Settings > Computer Use, select the intended browser and complete its plugin/extension setup until it shows Manage. Use the same browser profile in which the extension is installed. In the extension's Details page, enable Allow access to file URLs for local-page/file-upload tasks. Then retry a lightweight browser inventory in the Logo Agent session before any layout changes. A successful connection must expose the actual existing tab; setup instructions alone are not verification.

Official setup: https://learn.chatgpt.com/docs/chrome-extension

## Logs and memory

Every agent keeps a short record of each run, so a new chat can continue without re-reading old conversations:
- **Run log** `log.jsonl`: one line per finished step, written to the request folder.
- **Handoff** `handoff.md`: a 100–200 word summary at the end of each run (Done, Open, Decisions, Next).
- **Project log** `project-log.md` in your Project folder: one line per run, linking to its handoff.
- **Project memory** `decisions.md` in your Project folder: the decisions you have confirmed for that client.
- **Team memory** `Memory/`: lasting preferences that apply to all clients. Ask the relevant agent to remember or update something; each agent maintains its own role-tagged memory and index listing, including Consultant. Select **Agent Upgrade** for shared rules or cross-role consolidation. No automatic upkeep schedule is implied.

To make a rule permanent, tell Agent Upgrade to move it into the role profile.

## Token usage

The dashboard's **Usage** section reads the session files Codex and Claude already save on this PC; agents don't count or report tokens themselves. It refreshes when the dashboard opens or when you click **Refresh usage**.
- **Ranking**: agents sorted from highest to lowest usage percentage over the last 7 days, combining Codex and Claude for each agent.
- **Usage %**: the agent or task's recorded tokens, including cached input, divided by all recorded tokens in that same period. Unattributed activity appears as **(no request)** and is included in the total. This measures activity share, not subscription quota or cost.
- **Recent runs**: the latest 25 tasks from the same 7-day period, with usage percentages instead of token counts. The denominator includes every run in the period, including those outside the displayed list. Percentages are rounded to two decimal places.
- **Time (min)**: from an agent's first to last response on a request, including time waiting for your replies.
- **Cache hit**: share of input reused from cache. Higher is better.
- **Highlighted runs** used over 2× that agent's usual total; worth a look.
- **Est. cost** uses `Dashboard/prices.json`. Codex model prices are blank until you fill them in. On a subscription plan the cost is notional.

Select **Consultant** to ask questions about any of this in plain words: what an agent did, what is still open, what the team remembers, and where tokens and time went. It only reads records; ask Agent Upgrade for changes.

Each run's figures are saved as `usage.json` in its request folder, and all runs in `Logs/usage.csv` (opens in Excel). To refresh without the dashboard, run `python Dashboard/token_usage.py`.

## Default permission preference

Nina's default for all agents: proceed with authorized work without asking for routine permission or repeated confirmation. Treat the request, established destination and prior authorization as permission for necessary in-scope reads, edits, saves and technical checks. Make reasonable reversible implementation choices and save directly. Ask only when missing information materially changes the deliverable, an action exceeds the authorized scope, or explicit approval is required for publishing, client contact or by the host/tool. Do not bypass host security or approval controls. This preference does not expand the selected role's scope.

## Folder organization

See [FOLDER GUIDE.txt](FOLDER%20GUIDE.txt) for the folder map. Use your supplied **Project** folder for project files, checklist locations and client decisions. The team-local `projects/` folder has been retired; its prior records are preserved as inactive history in `Archive/Backups/20261120-retired-project-memory/`. Historical team snapshots are under `Archive/Backups/`. Saved request and session paths remain stable.
