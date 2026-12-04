---
name: blender-booth-render
description: Low-cost booth rendering in Blender - booth kit assembly, artwork textures, lighting, fixed cameras and render settings.
---

# Booth rendering in Blender

For exploratory shell/geometry studies follow AGENTS.md Fast exploratory Blender studies. Default to `--mode concept --scene-only`: editable scene plus minimal machine readback, no images/exports. Blender owns derived input from the frozen Design brief and bounded technical revisions. Full rendering workflow below applies to normal delivery or requested images.

## Headless build (default)
Blender does not need to be open. One command builds, checks, saves and reports:
```
"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" --background --factory-startup ^
  --python ".agents/skills/blender-booth-render/build_booth.py" -- ^
  --spec "<project>/Booth/02 Plan/booth-spec-asdrawn.json" --out "<project>/Booth/06 Render" ^
  --mode model|render --version vNN [--artwork "<folder of G-id images>"] [--extra "<project>/Booth/06 Render/scene-extra-vNN.py"] [--width 3000] [--samples 64]
```
- **massing** (size guide, stages 2-3): `--mode massing --booth 6000x6000x4490 --open front --view low-left --out "<project>/Booth/00 Preview/guides" --version vNN` (no spec needed; views low-left, low-right, front, high-left, high-right; `--aspect 4:3`, `--fill 0.6`, `--wall 2500`). Renders `size-guide-<view>.png`: to-scale floor with 1 m grid, closed walls, orange height-limit frame, 1.75 m figures, labels; plus a short .md. Mood Image Generator attaches it with actual selected references and relevant edit/detail sources, mapping every input role/order explicitly per call.
- **structure** (technical helper; historical pilot in `structure-sketch` is non-operative): `--mode structure --spec "<...>/structures/S1.json" --out "<project>/Booth/00 Mood/vNN/structures" --version v01`. Writes `<id>-clay.png` (clay image), `<id>-lines.png` (outline check), `<id>-hand.png`, `<id>-structure.json` (labels, light cones, must-have counts) and the labelled sheet `<id>-sketch.png` (drawn by `structure_sheet.py` with system Python).
- **concept** (Workflow v4 stage 7): `--spec "<project>/Booth/02 Plan/concepts/vNN/concept.json" --out "<project>/Booth/00 Preview" --version vNN [--stage dark|pale] [--hero left|right]` (defaults from the spec's `render` hints). Studio stage (dark glossy or pale floor), soft key/fill/top area lights, spots from small `light` housings, emissive light lines with bloom, AgX colour. Writes `<id>-hero.png` (raised three-quarter, framed to the booth), `<id>-front.png` (eye level), `<id>-top.png` (orthographic plan), `<id>-concept-vNN.blend`, `.glb`, `<id>-report.md/.json` (bbox per element, max height vs venue, footprint, counts by type, unsupported shapes). Default 1920 px, 96 samples. Stop for Nina's G3.
- **model** (Stage 11): full materials, `.blend` + `.glb` + `report.md` -> `model/vNN/`. Gate: report shows 0 bounding-box mismatches.
- **render** (Stage 12): model + hall light, key light, spots from `light` elements, artwork from `--artwork` (file named by graphic id, e.g. `G1.png`; missing = flat placeholder, listed), all four cameras -> `renders/vNN/` + `.blend`.
- Shapes from the booth-spec shape fields are built: `arc` (curve in plan), `profile` (extruded outline), `cylinder` (axis z), `rounded_u` (portal with rounded top corners; `finish_faces` front/outer_reveal/inner_reveal), `curved_ribbon` (move/line/arc path, e.g. LED lines), `band` (curved fascia/crown band: plan path with rounded corner returns, top and bottom edges as smooth curves through a few control points, optional `underside_glow`/`top_glow`), `cutouts` (rect, circle, arch; boolean), `tilt`. Any other kind is built as its bounding box and listed under Unsupported in the report: send it to Agent Upgrade, never accept it silently. Rotated/tilted evaluated extents are checked too: exact for boxes or explicit expected bounds, otherwise containment in the transformed shape envelope; the report names the check.
- Materials follow `finish` (palette key or hex) and `finish_description` (matte, satin, gloss/acrylic/laminate, timber-look, metal, carpet, plus patterns `water ripple` = rippled glowing panel, `backlit` = glowing panel, `ribbed` = horizontal grooves every `rib_spacing_mm`, default 150); screens are dark glossy with a faint glow; thin `light` strips are emissive.
- Concept mode also renders `<id>-sketch.png` (white surfaces, black outlines from the hero camera; Freestyle, Workbench outline fallback) and `<id>-sketch-compare.png` (spec `mood_annotated` sheet, or the mood, on the left) for the active technical match loop.
- Concept stage backdrop (not booth, not in the bbox check): a dark hall void with slim trusses just above the walls, inset behind the headers, seen only through the open ceiling from cameras below it (hidden in the top view and from higher cameras); `render.hall_roof: false` turns it off. Glowing coves, backlit strips above 2 m and band `underside_glow` get soft area lights so the glow washes the walls below.
- Concept mode uses `render.hero_camera_mm`, `render.hero_target_mm`, `render.lens_mm` and `render.aspect` when present (Design's mood-matching viewpoint), writes `<id>-compare.png` (spec `mood_image` or `--mood <path>` on the left, hero render on the right) and checks `mood_inventory` (technical match loop follows AGENTS.md; no separate unsolicited visual QC): kept/replaced parts without rendered elements are listed as inventory problems; dropped and replaced parts are listed for Nina's G3.
- The helper is owned by Agent Upgrade: do not edit it. Project touches go in `scene-extra-vNN.py` (gets `bpy`, `scene`, `spec`, `objects` by id, `M` = 0.001). Ask Agent Upgrade for helper changes.
- It refuses to write into a version folder that already has files: use the next vNN.
- Read `report.md` as text; look at an image only small (512 px or less) and only to check a named problem.
- The Blender MCP (open app) is only for when Nina wants to watch or adjust a scene live.

## Scene setup
1. Headless by default (above). With the Blender MCP only: `get_addon_status`, `get_scene_info`. Read valid engine names from Blender rather than guessing; look shader nodes up by type, not name.
2. Import the FreeCAD glTF/OBJ, or build from `Library/booth-kit.blend` by script from `booth-spec-asdrawn.json` (one object per element id, named with that id; shaped elements from their shape fields).
3. Check every object's bounding box against the spec as text before lighting.

## Booth kit (Library/booth-kit.blend)
Generic parametric parts: wall panel, fascia, column, counter, plinth, shelf, screen, LED wall, lightbox, raised floor with edge, ramp, truss, spotlight, stool, plant, human scale figure, hall floor. No client content. Add parts as needed and note them in the handoff.

## Materials and artwork
- Principled BSDF per finish from the spec palette; matte for painted MDF, slight gloss for laminate, emissive for lightboxes and screens.
- Graphic panels: image texture on the panel face, mapped to the visible size; never stretch. Missing artwork: flat palette colour and listed as placeholder.

## Lighting
Exhibition hall feel: soft overall world light, a key area light from the front-left aisle, booth spotlights from the spec, emissive panels. Avoid blown highlights and crushed shadows.

## Fixed cameras
`CAM_front` (eye level 1600 mm, centred, front aisle), `CAM_3q_left` and `CAM_3q_right` (three-quarter from the open corners), `CAM_aerial` (high three-quarter showing layout). Add people for scale in the hall, not blocking the booth.

## Render settings
- Check renders: 960 px wide, low samples, denoise on.
- Client renders: 3000 px wide (or Nina's size), samples enough for no visible noise, denoise on, PNG.
- Save to `Booth/06 Render/renders/vNN/<camera>.png`; report paths, resolution and samples. Use `look` with max_size 512 or less, only to check a specific problem.

## Component and incremental builds

Read [component guide](component-guide.md) for the authoritative fields and commands. `--resume <prior.blend>` selectively reuses managed element meshes; `--draft` is concept-only hero output, default 960 px/24 samples, explicitly not a full G3 package. Preserve prior scenes and use a new version. Stage/cameras/lights are refreshed; report actual reused/rebuilt/updated/retired IDs and timings. Custom extra scripts conservatively force full rebuilding, followed by evaluated geometry readback. Rotated shapes use a named envelope check unless exact expected world bounds are supplied. No speed promise or unsolicited visual QC.
