# Start here: 3D booth team

## What this team does
You describe a booth in words (what to build, size, open sides, theme, budget, venue, client must-haves). You also give the reference image(s) you want (the team searches the library only if you ask). The team makes the agreed mood directions, fits that look to your real booth, checks it can be built, builds it in SketchUp for you to render in V-Ray, then draws the 2D package in AutoCAD for your approval and release. You choose; the team does everything in between automatically.

## Workflow v4: moods design, design moves build, the match loop checks (Nina 2026-11-27)
1. Brief, your references (**G1**) and mood selection (**G2**).
2. SketchUp layout; you approve **GL**.
3. Design fit, construction advice and SketchUp 3D / V-Ray; you render and approve **G3**.
4. Planned spec, AutoCAD drawing package and automatic **spec_check**.
5. You approve drawings (**G4**) and release (**G5**).

No automatic return to SketchUp or V-Ray after AutoCAD. Further model/render work requires your explicit request. Class requirements and earlier gates remain unchanged.

Autopilot: say "autopilot G1-G2" and Design picks the reference and mood for you; you then see the concept render first.

References are inspiration by default; ask for a selected feature or close adaptation when wanted. The team can find structure, furniture, material or lighting references for optional refinement. If the mood works, skip it. Clear local edits go directly to Mood; architectural or style changes go through Design. Planner extracts class requirements once. See AGENTS.md for the authoritative initial/revision modes.

## The agents
| Agent | id | Job |
|---|---|---|
| Planner | `planner` | Brief with booth type and must-have list, concept spec, planned spec and build script. |
| Construction Consultant | `construction_consultant` | One short feasibility check of the fitted concept, with a same-look alternative for every "no"; drawing reviews only on request. |
| Design Consultant | `design_consultant` | Records your reference images (library shortlist only on request), fits the chosen mood to the real booth, palette, materials, lighting mood and render appeal. |
| AutoCAD Drafter | `autocad_drafter` | 2D booth plan and elevations in AutoCAD from the build script; fixes every spec_check item. |
| FreeCAD Modeler (paused) | `freecad_modeler` | Parametric 3D model and contractor drawings, only when you name it. |
| Revit BIM (paused) | `revit_bim` | Revit deliverables, only when you name it. |
| Three.js Preview (retired) | `threejs_preview` | Optional browser orbit viewer of Blender's `.glb`, only when you ask. |
| SketchUp Drafter | `sketchup_drafter` | Proposes the floor-plan layout after the mood and revises it with you until you approve. |
| Mood Image Generator | `mood_image_generator` | Agreed reference-based moods and one-image revisions from frozen instructions; never to scale. |
| Blender Render (retired) | `blender_render` | Retired 2026-12-01: SketchUp + V-Ray replaced it. |
| SketchUp Builder | `sketchup_builder` | Builds the mood size guide and the SketchUp models headlessly from the spec. |
| SketchUp V-Ray | `sketchup_vray` | Makes the model render-ready (V-Ray materials, studio, scene tabs) and small live adjustments; you render. |
| Rendering Consultant | `rendering_consultant` | Scores renders for client quality, only when you ask. |
| Reference Agent | `reference_agent` | Reference index, library tags, change notices to consultants. |
| Consultant | `consultant` | Answers questions about logs, rounds, tokens and time (read-only). |
| Agent Upgrade | `agent_upgrade` | Roles, tool access, profiles, skills, helpers and app connections. |

## The dashboard
Double-click **Open Dashboard.cmd**. It opens `http://127.0.0.1:8743` (Astra's dashboard uses 8742, so both can run together).
- **Live team board:** a card per active role; paused/retired roles are hidden, with historical profiles retained. Green pulsing = working now, amber = waiting for another agent or you, red = blocked, grey = stale, blue = done.
- **Booth pipeline:** type the project folder in the Project box and the board follows that booth stage by stage (Brief/reference/mood, SketchUp layout, SketchUp 3D/V-Ray, AutoCAD/spec_check, Nina approval/release) with the latest review round and verdicts.
- **Recent steps:** the last 20 logged steps from all agents.
- **Send:** choose **Team (Coordinator)** for a whole booth, or one agent, write the request, and Send.
- **Usage:** tokens, time and estimated cost per agent.

## How to ask
- **Whole team:** "Team, new booth for <project path>: 6 x 6 m, one open side, theme ..., class B, reference image attached." (No reference? Say "search the library" and Design makes a shortlist.)
- **Layout (GL):** "GL: move the meeting table to the back corner and make the counter 120 cm." Or edit the SketchUp plan yourself, save it, and say "GL: read back my edits". "GL: approved." ends the loop.
- **At a gate:** "G1: references 2, 4 and 7." / "G1: reference 2 with the colours of 5." / "G2: mood 3, but lower the canopy." / "G3: approved." 
- **One agent:** "Construction Consultant, check the latest drawing in <project path>."
- **Records:** "Consultant, how many review rounds did the last booth take?"
- **Team changes:** "Agent Upgrade, add a Lighting Designer role."

## Before the first run
1. **Mood pictures:** run the team (or the Mood Image Generator) from **Codex**, which has image generation with image input. Claude writes the prompt only.
2. **SketchUp 2026:** open it and click Extensions > MCP Server > Start Server when the team reaches the size guide, the concept and pre-CAD V-Ray setup (stage 7). The model builds run without opening SketchUp. Blender is no longer used.
3. **AutoCAD:** open full AutoCAD (not LT) with a saved drawing; OmniBridge connects to it. In Claude, approve the `omnibridge` server from `.mcp.json` the first time it asks.
4. **Artwork:** concept graphics from Astra's Image Generator, print artwork exports from Astra's Affinity Designer.

## Where things go
- Team rules: `AGENTS.md`; profiles `.codex/agents/`; tool policy `.codex/role-policy.json`; skills `.agents/skills/`.
- Library: `References/booth-library/` (images, thumbs, `tags.json`); consultant knowledge `Knowledge/`; team memory `Memory/`; logs `Logs/`; requests `Requests/`.
- Each client project: `<project>/AI Agent Info/` (decisions, project log, index) and `<project>/Booth/` (00 Mood with shortlist and moods, 00 Preview concept renders, brief, plan, CAD, render, reviews, references).

## Rules worth knowing
- Actual selected references and the SketchUp size guide are always attached; revisions also include the edit target and relevant detail sources. Input roles are named per call.
- "Wooden structure" in a client brief means the build method, not visible timber.
- Must-haves can be built into the feature (TVs inside frames, storage behind the feature wall).
- Mood pictures are never to scale; the SketchUp model is.
- Open ceiling: no ceiling panel covering the booth or its rooms. Fascia bands and crown rings around the edge are fine (even deep, with lights underneath), but the middle stays open so you see the hall above.

Component pilots can use a hero-only draft and reuse the prior SketchUp model. Hidden geometry stays explicitly assumed; full requirements and gate outputs remain mandatory. The exact interface is in `.agents/skills/blender-booth-render/component-guide.md`.

## SketchUp + V-Ray (the 3D pipeline, Nina 2026-12-01)

No Blender any more: **SketchUp layout floor plan -> SketchUp 3D -> V-Ray render**, for every project.
1. **Size guide (stage 2):** SketchUp Builder makes a to-scale massing model without opening SketchUp, then exports the picture from the open SketchUp; it goes into every mood next to your reference.
2. **Layout (3L):** SketchUp Drafter draws the floor plan; you edit it until you approve (GL).
3. **3D (stage 7):** SketchUp Builder makes the SketchUp model from the spec without opening SketchUp (under a second) and checks every size.
4. **V-Ray (stage 7):** open **SketchUp 2026** and click **Extensions > MCP Server > Start Server** (each time you open SketchUp). Save or close any open model first. SketchUp V-Ray makes the model render-ready: V-Ray materials, studio, and Hero/Front/Top scene tabs with the right lens. **You render**: click a scene tab, render in V-Ray, save the image (the agent renders only if you ask). Tell it where your hero image is and it makes the mood comparison.
5. At G3 you can ask for small live tweaks (material, light, camera, a small nudge); geometry tweaks are reported back so the next spec includes them.

There is no automatic mood match score any more (it was Blender-only); Design checks the silhouette against the mood instead. The old Blender procedure is backed up in `Backups/2026-11-30-workflow-v4-blender/` and `Backups/2026-12-01-sketchup-only-pipeline/`.

## Exploratory shell studies

Shell studies now go from Design directly to SketchUp Builder (editable .skp only by default, bounded technical revisions by the same agent); the old Blender study rules in AGENTS.md are history. Planner returns for the normal complete concept and CAD.
