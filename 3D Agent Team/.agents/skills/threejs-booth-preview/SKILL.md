---
name: threejs-booth-preview
description: Build low-cost interactive Three.js booth concept previews from resolved dimensioned concept specs, before detailed CAD. Use for concept layout selection, not final renders or generated mood imagery.
---

# Three.js booth preview

Owner: `threejs_preview`. Default Stage 2b replaces mood images. Nina owns visual QC and selection; save directly after technical checks. This skill authorizes neither design decisions nor software installation, publishing or external uploads.

## Input and ownership

Read the request's project root and current project records. Design owns dimensioned concept schedules; Construction gives one consolidated response; Design applies required changes once. Planner serializes the resolved layouts into `Booth/02 Plan/concepts/vNN/concept-A.json`, `concept-B.json`, `concept-C.json`. Preview owns only `Booth/00 Preview/vNN/` and its project-index entry. Never edit Planner's input JSON to make rendering succeed.

Each input uses [booth-spec](../booth-spec/SKILL.md): mm; x along front, y into booth, z up; footprint and open sides; venue height; stable element IDs, finite x/y/z/w/d/h/rot; palette/finishes; explicit shape data. Add approach, status `concept`, exact source/version references and assumptions. Counts, source-required systems and placements must match Design's requirements checklist. Geometry-affecting unknowns block the affected option and go to Planner/Design through `preview-threejs_preview-to-planner-r<n>-request.md`; never guess from an image.

## Build and deliver

Use the reusable generator, batching resolved options into one viewer:

```powershell
python .agents/skills/threejs-booth-preview/scripts/build_preview.py --spec "<project>/Booth/02 Plan/concepts/v01/concept-A.json" --spec "<project>/Booth/02 Plan/concepts/v01/concept-B.json" --spec "<project>/Booth/02 Plan/concepts/v01/concept-C.json" --output "<project>/Booth/00 Preview/v01"
```

Use a new version directory. Output is `index.html`, source-linked technical reports and any required supporting files. The helper supports boxes and simple polygon profiles in plan/elevation. Other forms must be implemented faithfully by the preview owner or returned as unsupported; never substitute an unlabelled box for a signature shape. Any proposed simplification needs Design's decision first. Preserve all source files and intervening edits.

The view needs option selection, orbit/zoom, top/front/isometric views, solid faces plus edges, and element IDs/dimensions. Fixed-camera option comparisons use the same camera/scale. Use plain palette colours; no panel artwork production, AI generation or photoreal rendering. Geometry is dimensioned concept massing, not a construction-approved model.

The helper uses a pinned Three.js version from a CDN, with matching core/addon versions. This requires internet access for the browser dependency, but no image-generation credits or uploading project data. Never claim offline support. If the dependency is unavailable, report the runtime limitation; do not claim a working preview. Serve only the output directory on loopback if necessary:

```powershell
python -m http.server 8765 --bind 127.0.0.1 --directory "<project>/Booth/00 Preview/v01"
```

Report the actual available local port and opening instructions. Do not install dependencies or change app settings without Nina's approval.

## Checks and handoff

Verify file saving, source hashes, IDs/counts, dimensions, rotations, footprint/height bounds and supported shapes. Report unknowns and known limits explicitly. Bounds checks do not establish circulation, collision-free assembly, structural safety or venue approval. Basic runtime checks should verify module loading and controls when browser access is available; if not tested, say so. No separate AI visual-QC pass or visual polishing loop unless Nina asks.

Stop for Nina to select/mix options. Design writes `preview-design_consultant-r<n>.md` with the chosen versions/features/IDs/dimensions. Planner then writes the official planned spec and CAD build script. A mix with new feasibility issues returns only changed elements for advice. Final CAD approval and Blender production remain separate.

## Delegation for speed

Reuse one agent per specialist and batch A/B/C. Independent reference/venue gathering and preparing the empty reusable viewer can overlap with Design or Construction. Project geometry waits for the resolved concept JSON. Do not run Design changes and Construction review against different versions, spawn a visual reviewer by default, or regenerate all options for a one-option correction.

## Decorative design trial handoff
For the trial adopted on 2026-11-27, Planner includes `reference_images` (exact paths and adapted structural features) and `design_features` (feature IDs, intended visual effect, retained/replaced status and mapped element IDs). Read these metadata even if the reusable generator ignores extra fields. Include their source paths and feature-to-element correspondence in the preview report/handoff for Nina's comparison. Flag missing mappings or unsupported geometry before claiming a complete preview. Geometry support limitations must not silently erase the design. See AGENTS.md Reference-led decorative design trial.
