# 3D booth team rules for Claude

This team is written for both Codex and Claude. When Claude runs it, follow the same rules:

@AGENTS.md

## Notes for Claude
- Follow AGENTS.md active Workflow v4 initial/revision modes, gates and technical match loop. Nina supplies the reference images by default (2026-11-30); search the library only when she asks; use the agreed mood count and optional targeted refinement. Earlier workflow sequences are non-operative history.
- Agent profiles are in `.codex/agents/*.toml`. When Nina names an agent, read its profile and apply its `developer_instructions` in this chat.
- When Nina asks the team for a booth, act as the Coordinator in AGENTS.md. Run each agent as a subagent with its profile path, the project path, exact inputs and the output file it must write.
- Mood Image Generator (stage 3) needs real image-to-image generation with the actual selected references, SketchUp size guide and relevant edit inputs attached and their roles explicit. Claude has no built-in image generation here: in Claude, write `reference-analysis.md` and the prompt to `mood-sheet.md`, say no image was made, and hand stage 3 to Codex. Never generate from text only. Connected services such as Canva or Recraft image generation are not approved unless Nina approves them.
- **3D is SketchUp + V-Ray only (Nina 2026-12-01): SketchUp layout floor plan -> SketchUp 3D -> V-Ray render.** Blender is retired. The mood size guide is made by SketchUp Builder (`size_guide.py`), the concept and final model by `build_skp.py` (headless), and V-Ray render-ready scenes by SketchUp V-Ray through the `sketchup` MCP (Nina starts Extensions > MCP Server > Start Server in SketchUp); Nina renders. See AGENTS.md "SketchUp + V-Ray pipeline" and the sketchup-vray-booth skill. Three.js Preview is retired.
- Layout stage 3L (Nina 2026-11-30): after G2 the SketchUp Drafter proposes the floor plan with `build_plan.py` (headless plan picture + SketchUp plan) and iterates with Nina until GL; stage 4 builds on the approved layout.
- Team skills are in `.agents/skills/<name>/SKILL.md`.
- Connections: AutoCAD through OmniBridge (`.mcp.json`; full AutoCAD only), SketchUp headless (SketchUp C API) and live SketchUp through the `sketchup` MCP; Blender retired 2026-12-01, FreeCAD and Revit paused for now (FreeCAD MCP, revitmcp). Check the actual connection before claiming a save.
- Claude Code's own auto-memory is personal to this machine; team knowledge goes in `Memory/`, consultant knowledge in `Knowledge/`, client decisions in the project's `decisions.md`.

## Library knowledge

By default Nina supplies the reference images. Only when she asks for a library search does Design use `References/booth-library/tags.json` and the `booth-reference-shortlist` skill to pick matching references; Mood Image Generator reuses `Knowledge/mood/style-guide.md` for presentation clauses. No routine full-library rescan; refresh only new or changed images.
