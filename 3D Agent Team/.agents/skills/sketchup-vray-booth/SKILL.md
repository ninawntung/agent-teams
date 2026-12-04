---
name: sketchup-vray-booth
description: SketchUp tools for the booth team - the layout plan after the mood (SketchUp Drafter, gate GL, all projects) the mood size guide, and the SketchUp + V-Ray 3D pipeline (headless C API build, then live V-Ray through the sketchup MCP). The only 3D pipeline since 2026-12-01; Blender is retired.
---

# Booth in SketchUp + V-Ray (the 3D pipeline, Nina 2026-12-01)

Every project: SketchUp layout floor plan -> SketchUp 3D -> V-Ray render -> AutoCAD/spec_check -> Nina drawing approval/release. Nina 2026-12-02: the default workflow ends with AutoCAD + spec_check, Nina drawing approval (G4), then Nina release (G5). Do not automatically return to SketchUp or V-Ray after AutoCAD. Further modelling or rendering requires a new explicit request; earlier gates, class requirements, technical checks and release authority remain unchanged.
Blender is retired. Two roles share the 3D part of this skill:
**SketchUp Builder** (`sketchup_builder`, headless initial design) and **SketchUp V-Ray** (`sketchup_vray`,
live V-Ray and minor adjustments).

## 0. Layout plan (SketchUp Drafter) - every project, after G2 (Nina 2026-11-30)
```
python -I ".agents/skills/sketchup-vray-booth/build_plan.py" --layout "<project>/Booth/02 Plan/layouts/vNN/layout.json"
python -I ".agents/skills/sketchup-vray-booth/build_plan.py" --readback "<Nina's edited>.skp" --layout "<...>/vNN/layout.json" --version vMM
```
- Headless (SketchUp need not be open), about 0.3 s. Writes next to layout.json: `<project>-layout-vNN.png` (plan picture
  in Nina's style: blue floor, black walls on the closed sides, white items, labels, dimensions in cm),
  `<project>-layout-vNN.skp` (editable plan: one group per item named by id, labels, dimensions, scenes Plan and 3D, mm)
  and `layout-report.md/json` (inside footprint, overlaps, every requirement placed, height cap). Never overwrites.
- layout.json = booth-spec format with `status: "layout"`: `footprint` (width, depth, open_sides), `venue.max_height`,
  `walls` {height, thickness} (walls are added on closed sides unless the layout has wall elements),
  `requirements` [{id, item, qty}], `elements` [{id, type, label, x, y, w, d, h?, rot?, shape?/kit?, requirement,
  on_wall?}], optional `dims` [{from, to, offset, label?}], `plan_units` cm. Labels use `
` for line breaks and
  sizes in cm, like Nina's plans. Tables with chairs: `kit: "meeting_round_4"` (+ `table_radius`); round items:
  `shape: {kind: cylinder, radius}`; L or odd shapes: `shape: {kind: profile, plane: plan, points}`.
- Readback turns Nina's moves, rotations and resizes in SketchUp into the next layout version (`changes_from_vNN`);
  items she deleted are listed, not removed, until she confirms. Then draw the new version.
- The approved layout's ids and positions carry into Design's stage 4 and the concept spec.

## 0a. Authorized live layout revisions

For authorized small layout adjustments, keep one continuing SketchUp Drafter working through MCP in the current open plan. Inspect model identity, unsaved changes and affected geometry; preserve user edits. Do not reload, rebuild headlessly or create another version by default. Follow Nina's save/backup direction, including the same version when requested. Concept/final-model adjustments remain with their owning role.

Run a separate runtime ping before a short readback; an outside port-listener check is not proof of a working MCP. Use small, syntax-safe eval calls and undoable model operations. Apply the bounded edit, read back affected dimensions, save as authorized and confirm the result promptly; then synchronize layout.json, requested plan export and targeted technical checks using filesystem tools. Do not put complex filesystem record processing inside Ruby eval. Keep authoritative records aligned before declaring completion, preserving stable ids, transforms and requirements; no routine redesign handoff or extra visual QC.

After a timeout or empty response, do not blindly retry a possible mutation. Let the pending call resolve, then test one separate ping and inspect actual state before continuing. If that fails, stop writes and route connection diagnosis to Agent Upgrade; Nina restarts the MCP server only when necessary. Never restart/reload the model to hide unknown execution. Normal GL, creative direction and final-release gates remain with Nina.

### Targeted seam cleanup after a reported visible defect

Inspect nested group/component entities with their accumulated world transforms. Identify duplicate geometry and coplanar/internal boundaries before editing. Test whether an edge intersects the target range, not only whether both endpoints are inside: a long edge can cross the repair area and escape a containment filter.

Split a spanning edge at the repair boundary (convert world split points into its owning entities' local coordinates). Hide only the redundant segment; dissolve only when adjacent faces remain intact. Remove internal reveal triangulation lines selectively. Preserve infill surfaces, lower opening edges, door geometry and outer wall boundaries. Do not disable all edges through display style or blanket-hide opening perimeters. Use the live undo/save procedure above.

When Nina says the visible defect remains, capture the exact region before and after with the same camera/framing and compare that region. Report the observed result, not just the number of hidden edges. This verification answers her defect report; it does not introduce routine unsolicited visual QC or imply broader gate approval. Save directly and synchronize the geometry record.

## 0b. Mood size guide (SketchUp Builder) - stage 2, replaces Blender `--mode massing`
```
python -I ".agents/skills/sketchup-vray-booth/size_guide.py" build --booth 6000x6000x4490 --open front --view low-left ^
  --out "<project>/Booth/00 Preview/guides" --version vNN [--aspect 4:3] [--fill 0.6] [--wall 2500]
eval_ruby: load ".../vray_setup.rb"; ClaudeBooth.open("<skp from the build output>")
eval_ruby: ClaudeBooth.export_view("Hero", "<out>/vNN/size-guide-<view>-raw.png", width: 1448, aspect: "4:3", lens_mm: 28)
python -I ".agents/skills/sketchup-vray-booth/size_guide.py" finish --out "<project>/Booth/00 Preview/guides" --version vNN --view low-left
```
- `build` (headless, about 0.5 s) writes the scale-cue spec `size-guide-<view>.json` and the massing .skp under
  `vNN/sketchup/guide/`: floor with 1 m grid, closed walls on the non-open sides, orange height-limit frame, two
  1.75 m figures, and a Hero scene framed like the reference view (views low-left, low-right, front, high-left,
  high-right; booth fills `--fill` of the frame width). It prints the exact live and finish commands.
- The live export is a plain SketchUp view image (no V-Ray, about 1 s). `finish` adds a caption strip (sizes,
  height limit, open sides) inside the frame, keeping the aspect, and writes `size-guide-<view>.png` + `.md`.
- Mood Image Generator attaches the PNG with the actual selected references, mapping input roles per call.

## 1. Headless build (SketchUp Builder) - SketchUp need not be open
```
python -I ".agents/skills/sketchup-vray-booth/build_skp.py" ^
  --spec "<project>/Booth/02 Plan/concepts/vNN/concept.json" --out "<project>/Booth/00 Preview" --version vNN
```
- Uses SketchUp's own C API (`SketchUpAPI.dll` in the SketchUp 2026 install). Nothing opens on screen; a
  126-element booth builds in under a second.
- Writes `<out>/sketchup/vNN/<project>-concept-vNN.skp`, `report.json`, `report.md`. Never overwrites: use the
  next vNN. Separately requested post-CAD model only (never automatic): `--spec "Booth/02 Plan/booth-spec-asdrawn.json" --out "<project>/Booth/06 Render" --label model`.
- Reads the booth-spec schema exactly like the Blender builder: boxes, `rot`, `tilt`, `scale`, `arc`, `profile`,
  `cylinder` (z), `rounded_u`, `curved_ribbon`, `band` (plan path, rounded corners, smooth top/bottom),
  design moves (`wrap_frame`, `slats`, `stepped_fascia`, `canopy`, `stripe_l`, `slanted_panel`), kits,
  `parent_id` (nested groups), `instance_of`, and `cutouts` (rect/circle/arch through the front/back of box or
  elevation-profile elements). Anything else is built as its bounding box and listed under Unsupported, never
  silently: send it to Agent Upgrade.
- Model contents: one group per element named by its id, tagged `BOOTH-WALL`, `BOOTH-FASCIA`, `BOOTH-FLOOR`,
  `BOOTH-COUNTER`, `BOOTH-FURNITURE`, `BOOTH-AV`, `BOOTH-LIGHT` or `BOOTH-OTHER`, with an attribute dictionary
  `booth` (spec fields, spec path and version); assemblies are parent groups; faces welded, oriented outward and
  curves softened; materials `mat <id>` (palette colour) carrying `booth_render` hints (roughness, metallic, coat,
  emit, pattern) for V-Ray; scenes **Hero** (spec `render.hero_camera_mm/target/lens/aspect`), **Front**, **Top**;
  units mm.
- Gate for handing over: `report.md` shows 0 missing, 0 bounding-box mismatches, footprint and height OK.
  The readback reopens the saved .skp, so this checks the real file.

## 2. Live V-Ray (SketchUp V-Ray) - through the `sketchup` MCP
Pre-check: SketchUp 2026 open, **Extensions (延伸程式) > MCP Server > Start Server** clicked (each session),
then the MCP `ping`. (The retired Blender MCP add-on used the same port 9876; never run both live.)

```
eval_ruby: load "C:/Users/YOUR-NAME/Desktop/agent-teams/3D Agent Team/.agents/skills/sketchup-vray-booth/vray_setup.rb"
eval_ruby: ClaudeBooth.open("<...>.skp")      # refuses when the open model has unsaved changes
eval_ruby: ClaudeBooth.setup(stage: "pale", width: 1600, aspect: "4:3", lens_mm: 58)   # stage/aspect/lens from the spec render hints
eval_ruby: Sketchup.active_model.save
```
**Render-ready, Nina renders (Nina 2026-11-30).** The agent stops here: V-Ray materials, studio, output size and the
Hero / Front / Top scenes with the spec lens are saved in the .skp (about 1.5 s for 130 materials). Nina clicks a scene
tab in SketchUp and renders and saves the images herself. The agent renders only when Nina asks; then
`ClaudeBooth.view("Hero", lens_mm: 58)` right before `vray_render` (`preview=true`, ~10 s at half size, for a quick check).
When Nina has saved her hero image, make the compare image with
`python .agents/skills/sketchup-vray-booth/compose_compare.py <mood.png> <hero.png> <...>-compare.png`.
Write `vray-setup.md` in the version folder (materials converted, stage, resolution, scene lenses, anything not applied).

- `setup` converts every builder material to a V-Ray material from its hints (UI twins set: roughness via
  `reflect_glossiness_float`, `diffuse_color`, `metalness_float`; emissive parts get self-illumination that
  lights the scene), sets a soft studio (pale or dark environment, sun off, camera exposure off) and the output
  size, and saves the settings into the model, without which V-Ray ignores them.
- Framing: V-Ray keeps the scene's **vertical** angle and builds the output frame around it; `setup(lens_mm:)` and
  `view(lens_mm:)` set it from the spec lens (36 mm film across the image, as in Blender), so the window size does not
  matter. V-Ray renders the current view, and syncs a changed view a moment later.
- MCP V-Ray tools: `vray_list_plugins`, `vray_get`, `vray_set` (saves settings automatically), `vray_material`
  (metalness, roughness 0 = mirror / 0.2 satin / 0.6+ matte, base/reflect colour, opacity), `set_camera`,
  `vray_render` (`preview=true` = half size).
- Lights: `VRay::Command.create_spot_light / create_rectangle_light / create_dome_light` only create a
  definition; place it with `model.entities.add_instance` (it shines along local -Z). Use lumens (`units` 1);
  default units are far too weak. A dark room needs indoor exposure (ISO 800, f/4, 1/60) with
  `/CameraPhysical` exposure on.
- Metal in a dark scene reads black as a perfect mirror; use satin (roughness about 0.2) or give it bright
  surroundings to reflect.

## 3. Minor adjustments live (SketchUp V-Ray)
Allowed live: materials, lights, cameras, render settings, and small bounded geometry fixes inside the frozen
design intent (nudge, align, close a gap). After any geometry change run
`ClaudeBooth.diff("<concept.json>")` and write every changed element to
`<project>/Booth/00 Preview/sketchup/vNN/live-adjustments.json` (id, live vs spec bbox, why) and send it to
Planner, who folds it into the next spec version. The spec stays authoritative; never leave the model and the
spec silently different. Design-intent changes go to Design.

## Dimensional overhead signage (Nina 2026-12-01)

For dimensional signage on a booth overhead, make both words and logos as raised native/extruded geometry with real depth, faithful reference shapes and colours. Do not paste a flat image or photographic background onto the fascia by default; flat signage graphics require Nina's explicit request. This rule concerns dimensional signage, not printed panels or screens.

Retain source reference/vector provenance. A low-resolution raster trace may be approximate: disclose that limitation and never claim an exact official logo recreation without suitable vector artwork. Technical readback must confirm nonzero extrusion depth for lettering AND logo geometry along the sign's surface normal; a thick backing panel or tilted flat image does not satisfy this check. Follow existing save, ownership and review rules.

## Verified live/render troubleshooting

- Coordinate one runtime ping/readback at a time. A listener alone proves no application response. An idle duplicate connector can block the plugin's main-thread `client.gets`; Agent Upgrade inspects socket owners and startup behaviour before removing only the verified duplicate with authorization. Preserve the working bridge and SketchUp. Do not queue diagnostics behind a blocked call or restart/reload the model to hide uncertain state.
- For authorized native-file geometry changes, Builder may use the existing C API route efficiently while preserving native details. Back up the latest source, compare its hash before writing to catch intervening edits, save/read back and reconcile records. A disk hash cannot detect unsaved live changes: inspect/preserve those first and never overwrite them from a stale disk copy. Live V-Ray remains the shader/lighting/render-setup route; do not claim timing gains without measurement.
- An invisible object with white diffuse and opacity one may still have full refraction. Inspect the BRDF actually assigned to its faces, including transmission/refraction, opacity and translucency; correct only the intended material, export/persist it and reread both-side assignments. Preserve intentional glass elsewhere.
- For textured lightboxes, check the outward normal and material on the visible side. Preserve original pixels and UV placement; where both sides must show artwork, assign the exact source and UVs to both. Follow the actual emission-to-texture-to-bitmap chain after export. Conversion can invalidate material references or reset links: convert before assignment, reacquire references and finally reread actual assigned material and bitmap, not merely a named plugin's existence.
- For noisy or obscured native posters, inspect coplanarity with opaque walls before blaming image resolution or render sampling. Separate only the affected artwork minimally along the verified outward normal, preserving pixels, IDs and in-plane placement. Check actual light-instance scale/size; creation arguments alone may not determine the emitted source dimensions.
- Preserve Nina's current camera before diagnostics and restore only if no intervening user change occurred. For her reported defect, use bounded targeted renders and comparable framing before claiming the appearance is fixed. Disclose changed framing or incomplete checks. Technical values and successful save are not visual proof; this defect verification does not create routine QC or gate approval. Nina renders by default and owns final acceptance.

## Limits
- There is no automatic mood-match score, overlay or labelled sketch sheet (they were Blender-only). For G3 Nina
  gets her own hero/front/top V-Ray renders, the compare image, the build report and Design's silhouette check.
- V-Ray needs the live SketchUp (and its licence); only the build is headless.
- Helpers are owned by Agent Upgrade: do not edit them; ask for changes.
