---
name: booth-spec
description: Schema and folder layout for booth specs (planned and as-drawn), element ids, units, layers and the graphic panel list.
---

# Booth spec

Study exception: Blender may serialize its own derived build input from a frozen compact Design brief under `Booth/00 Preview/studies/vNN/`; record `status: "study"`, `study_brief` (exact source path/version), source authority and assumptions. It uses existing fields/stable IDs but is not an official concept/planned spec. Missing design intent goes to Design, not invention. Planner retains normal complete concept/CAD/planned-spec ownership. See AGENTS.md Fast exploratory Blender studies.

## Project folders
```
<project>/AI Agent Info/   decisions.md, project-log.md, project-index.json
<project>/Booth/00 Mood/         vNN/references-shortlist.md/.html/.jpg, references-selected.md, mood-selected.md (Design Consultant)
                                 vNN/mood-annotations.json, mood-annotated.png (Design Consultant, mood-annotate skill)
                                 vNN/mood-*.png (agreed count), mood-sheet.md, reference-analysis.md (Mood Image Generator; feel only, not to scale)
<project>/Booth/02 Plan/concepts/ vNN/concept.json (Planner; concept-<id>.json only when Nina asked for alternatives)
<project>/Booth/00 Preview/      vNN/<id>-hero.png, -front.png, -top.png, -compare.png, -sketch.png, -sketch-compare.png, .blend, .glb, <id>-report.md (Blender Render --mode concept)
<project>/Booth/01 Brief/        brief.md                         (Planner)
<project>/Booth/02 Plan/         booth-spec-planned.json, build-script.md (Planner)
                                 booth-spec-asdrawn.json          (AutoCAD Drafter)
<project>/Booth/03 CAD/          <project>-booth-vNN.dwg / .dxf   (AutoCAD Drafter)
<project>/Booth/04 Model/        .FCStd, TechDraw PDF/DXF, glTF/OBJ/STEP (FreeCAD Modeler)
<project>/Booth/05 Revit/        Revit outputs                    (Revit BIM)
<project>/Booth/06 Render/       model/vNN/ (.blend, .glb), renders/vNN/, scene-extra-vNN.py (Blender Render)
<project>/Booth/Reviews/         requests, reviews, responses     (see booth-review)
<project>/Booth/References/      client-specific references       (Reference Agent indexes)
```
Versions are `vNN` (v01, v02 ...). Never overwrite an earlier version.

## Coordinates and units
Millimetres. Origin = front-left floor corner of the booth footprint. x along the front, y into the booth, z up. Rotation in degrees about z.

## Schema
```json
{
  "project": "Client booth name",
  "version": "v01",
  "units": "mm",
  "footprint": {"width": 6000, "depth": 4000, "open_sides": ["front", "left"]},
  "venue": {"max_height": 4000, "notes": "aisle setback 0"},
  "difficulty": "medium",
  "palette": {"primary": "#0B2545", "secondary": "#13315C", "accent": "#EEB902", "neutral": "#F4F4F4"},
  "elements": [
    {"id": "W1", "type": "wall", "x": 0, "y": 3900, "z": 0, "w": 6000, "d": 100, "h": 3000, "rot": 0,
     "material": "painted MDF", "finish": "primary", "graphic": "G1", "notes": ""},
    {"id": "C1", "type": "counter", "x": 4200, "y": 600, "z": 0, "w": 1200, "d": 500, "h": 1050, "rot": 0,
     "material": "laminate", "finish": "neutral", "graphic": "G2"}
  ],
  "graphics": [
    {"id": "G1", "on": "W1", "face": "front", "visible_w": 6000, "visible_h": 3000, "bleed": 50,
     "source": "pending", "notes": "hero wall"}
  ]
}
```
Element types: `wall`, `fascia`, `header`, `portal`, `column`, `counter`, `plinth`, `shelf`, `screen`, `led_wall`, `lightbox`, `floor`, `raised_floor`, `ramp`, `storage`, `truss`, `light`, `furniture`, `plant`, `other`. `x, y, z` is the element's minimum corner before rotation; `w` along x, `d` along y, `h` along z.

## Shape fields (optional)
Without them an element is a box. With them, `x, y, z, w, d, h, rot` stay the element's bounding box (so height and footprint checks still work) and the shape is built inside it. Local coordinates are mm from the element's minimum corner.
- `"shape": {"kind": "arc", "radius": 2400, "side": "front"}` - a wall or counter curved in plan; `side` is the convex face.
- `"shape": {"kind": "profile", "plane": "elevation", "points": [[0,0],[3000,0],[3000,2200],[1500,2500],[0,2200]]}` - an outline extruded through the element's thickness: stepped or shaped wall tops, shaped fascia, arches (`plane`: `elevation` = u along w, v along h; `plan` = u along w, v along d).
- `"cutouts": [{"face": "front", "kind": "rect" | "circle" | "arch", "u": 600, "v": 900, "w": 800, "h": 1200}]` - openings through the element; `u, v` is the opening's lower-left corner on that face, a circle uses `w` as diameter.
- `"tilt": 10` - degrees leaning back about the element's bottom front edge.
- Standard furniture is one element with `kit` (bbox = the whole set; Blender builds it): `meeting_round_2|3|4` (round table + chairs facing it, about 2000 x 2000 for 4; optional `table_radius`), `table_round`, `bar_table`, `chair` (`facing` degrees), `stool`, `plant_pot`. Never model chair legs or table parts as separate elements.
Form ideas and their difficulty are in the `booth-form-library` skill. The AutoCAD Drafter draws shapes in plan and elevation, the FreeCAD Modeler models them, Blender Render builds them; none of them simplifies a shape to a box without a request to the Planner.

## AutoCAD layers (one per type group)
`BOOTH-SITE` footprint and aisles, `BOOTH-WALL`, `BOOTH-FASCIA`, `BOOTH-FLOOR`, `BOOTH-COUNTER`, `BOOTH-FURNITURE`, `BOOTH-AV` (screens, LED), `BOOTH-LIGHT`, `BOOTH-GRAPHIC` (graphic areas with their G-id), `BOOTH-DIM`, `BOOTH-TEXT`, `BOOTH-ELEV` (elevation views). Each drawn element carries its spec id as text or an attribute.

## Build script (Planner -> AutoCAD Drafter)
`build-script.md` lists, in order: drawing setup (units, layers, title block if any), footprint and site, each element with id and dimensions, elevations required (front, left, right, back), dimensioning rules, and the graphic panel list. It must leave no design decision to the drafter.

## Early concept specs and previews

Workflow v4: after Nina picks a reference (G1) and a mood (G2) and Design fits it to the booth, Planner writes versioned concept JSON using the schema above plus `concept_id`, `status: "concept"`, `reference_images`, `mood_image`, `mood_annotated` (Design's annotated sheet), `design_features` (feature ID -> element IDs), `requirements`, `sources` and `assumptions`, and render hints `"render": {"stage": "dark|pale", "hero_side": "left|right", "hero_camera_mm": [x,y,z], "hero_target_mm": [x,y,z], "lens_mm": 35, "aspect": "4:3"}` (camera matching the chosen mood), plus `mood_inventory`: `[{"id": "M01", "part": "dark wave housing", "status": "kept|replaced|dropped", "elements": ["..."], "reason": "..."}]` covering every visible part of the chosen mood. Extra shape kinds: `cylinder` (`axis`, `radius`), `rounded_u` (`radius`, `band`, `inner_radius`, `bottom_open`) with optional `finish_faces` {`front`, `outer_reveal`, `inner_reveal`}, `curved_ribbon` (`coordinate_space`, `width`, `depth`, `path` of move/line/arc commands). `band` for curved fascias and crown bands: `{"kind": "band", "plan": [[0,0],[3900,0],[3900,1500]], "corner_radius": 350, "thickness": 100, "inside": "left", "top": [[0,1150],[1600,760],[3000,560],[5400,600]], "bottom": [[0,0],[5400,0]], "underside_glow": "#7FE8E0"}` - `plan` is the visible face line in local plan mm (thickness grows to the `inside`, left of travel by default), `top`/`bottom` are 3-5 control points `[distance along the path mm, height mm]` joined by one smooth curve; optional `top_glow`; `finish_faces` `edges`/`back`. Default bottom edge straight on the wall-top line. Never give curves as dense point lists. `ribbed` finishes take `rib_spacing_mm` (default 150). `finish_description` (matte, satin, gloss, timber-look, metal, carpet) sets the render material. They are separate from the official planned/as-drawn specs. Design owns the dimensioned layout; Planner serializes without inventing geometry. Blender Render (`--mode concept`) reads these immutable inputs and writes the concept render and report; a shape it cannot build is listed as unsupported, never silently boxed. No concept render is construction approval.

## Optional component assemblies

The existing JSON remains authoritative. For assemblies, provenance/regions, parent/dependency IDs, linked instances, hidden geometry assumptions and pilot scope, read [component guide](../blender-booth-render/component-guide.md). Existing specs remain valid. Parent transforms are local; absolute transforms are unchanged without a parent. Keep inventory element links, labels, requirements and design moves. Planner serializes Design's resolved values; no second manifest.
