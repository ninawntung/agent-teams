---
name: structure-sketch
description: Technical labelled structure-sheet and outline-check helpers used by Workflow v4, with the non-operative v3 pilot retained as history.
---

# Structure sketch helpers and non-operative pilot history

Active workflow is AGENTS.md v4. Use the labelled sheet, must-have/One structure checks and outline helper within that workflow. The historical sequence below is not an instruction to run stages before G2; resuming a pilot requires Nina's explicit new direction.

## Historical v3 sequence (non-operative)

Structure first, mood second: the shape is decided at real size before any mood, so the mood and the 3D match by construction. This was the paused historical pilot; it is not the active workflow.

## Flow
1. **Brief** (Planner): as v2, including the client-tier must-have checklist (Class A/B/C) with IDs (R01...).
2. **References** (Design): `booth-reference-shortlist` by booth type and size tags; pick the **3 most different strong matches**.
3a. **Free-design option (Nina 2026-11-27):** of the 3 options, **2 come from references and 1 is Design's own shape from the theme** (`"origin": "free"`). Rules for the free option:
   - One signature move that expresses the theme as a building form, not a literal picture (water: a rising band, a layered ripple of fins, a pool-like recess; not a wave drawn as a sine line or a giant drop).
   - Built from the `booth-form-library` vocabulary; list the forms used in `form_sources` (e.g. ["curved wall", "lit header / light lines"]).
   - Professional proportions: feature about 25-40% of the open front; fascia or band 600-1200 mm deep on a 6 m front; walls 3000-3500 mm with the crown under the height cap; one focal point, everything else quiet.
   - Same must-haves, labels, kits and open ceiling as the other options.
   - `style_image`: one library image chosen **for materials and lighting only** (its shape is ignored); the sheet marks the option FREE DESIGN and shows that image as material/light reference.
   - Record at G1 in decisions.md whether Nina picked a reference option or the free one, so the team learns how often the free option wins.
3. **3 structures** (Design): one `structure.json` per reference in `Booth/00 Mood/vNN/structures/` (format below). Every must-have at real size, fitted into the feature where possible. 10-30 elements; no materials or colours yet.
4. **Sketches** (Blender Render), per structure:
   `blender --background --factory-startup --python .agents/skills/blender-booth-render/build_booth.py -- --spec "<...>/structures/S1.json" --out "<project>/Booth/00 Mood/vNN/structures" --mode structure --version v01`
   Writes `<id>-clay.png` (mood image 1), `<id>-lines.png` (outline check), `<id>-hand.png`, `<id>-structure.json` and the labelled sheet `<id>-sketch.png` (hand-style lines, handwritten labels with arrows, yellow light cones, reference, must-have tick list, labels hidden behind walls listed). Then combine:
   `python .agents/skills/structure-sketch/structure_sheet.py --combine S1-...-sketch.png S2-...-sketch.png S3-...-sketch.png --out "<...>/structures-G1.png"`
   **G1: Nina picks 1** (or asks for 3 more; no image credits used).
5. **2 moods** (Mood Image Generator, Codex): image 1 = the chosen `<id>-clay.png` (shape and size: "keep every wall, opening, band and part exactly where it is; only add materials, colour, light and finish"), image 2 = the structure's reference (style). For a free-design option image 2 is its `style_image`, with the line "use image 2 only for materials, finish and lighting, not for shape". Two clearly different colour directions (A: client/theme palette; B: contrast or accent variant). Open ceiling and the v2 mood rules still apply. Output `mood-A.png`, `mood-B.png` + `mood-sheet.md`.
6. **Outline check** (Coordinator, automatic), each mood:
   `python .agents/skills/structure-sketch/structure_overlap.py "<...>/<id>-lines.png" "<...>/mood-A.png"`
   `kept` >= 0.55 good; 0.40-0.55 look at the red areas of the overlay; < 0.40 the mood changed the structure: regenerate once with a stronger "keep the structure" line, then show it to Nina marked. Pilot calibration: matching clay 0.68-0.84, other structures and unrelated moods 0-0.25.
   **G2: Nina picks 1 mood** (or one-image revision).
7. **Refine** (Design): start from the chosen structure.json (not from reading the mood): exact sizes, then colours, materials and lights from the mood via the `mood-annotate` sheet. Then Construction (one check), Planner concept.json, Blender concept render and silhouette check, G3, as v2.

## Real directions (Nina 2026-11-27)
The 3 structures are 3 directions, not variants: give each a different main goal (e.g. meeting bookings, aisle capture, product demos, hospitality) and let the goal drive the layout. They must differ on at least 3 of 5 axes: layout and zoning (where storage, meeting, reception and displays sit), materials, lighting, visitor flow, brand story. Never reuse one interior layout with a different feature on top. Write a directions table in `references-selected.md` (option | main goal | layout | materials | lighting | flow | story) and put the main goal in each structure's `idea` so it shows on the sheet.

## One structure, not layers (Nina 2026-11-27)
Design the feature, walls and displays as one system:
- The feature connects: bands sit on wall tops (same height) or wrap the corner; portal legs become wall ends; posts stand against walls or frames. No gaps, no floating ends.
- Displays are housed: panels and TVs sit in bays, recesses, frames or between fins in the feature's language, parallel to their wall.
- Shared lines: display tops, band undersides and bay edges on 2-3 common heights and one module (e.g. 1000 mm).
- Walls continue the feature's lines with reveals, frames or steps.
The sheet's **One structure** box checks this automatically: features not connected to anything on the floor, features hovering 30-1500 mm above a wall they pass over, displays more than 30 mm off any wall or feature or turned away from it, and more than 3 display-top heights. Optional `role` per element (`feature`, `display`, `structure`, `item`) overrides the automatic guess. A structure with FIX lines is corrected once by Design before G1.

## structure.json (booth-spec subset)
```json
{"structure_id": "S1 flowing canopy", "title": "S1 Flowing canopy", "idea": "one sentence",
 "reference_images": ["<library image path>"], "status": "structure", "units": "mm",
 "origin": "reference | free", "form_sources": ["curved wall"], "style_image": "<library image, free option only>",
 "footprint": {"width": 6000, "depth": 6000, "open_sides": ["front"]}, "venue": {"max_height": 4490},
 "checklist": [{"id": "R04", "item": "reception counter", "qty": 1}],
 "render": {"hero_side": "left|right", "aspect": "4:3"},
 "elements": [{"id": "CT", "type": "counter", "x": 4200, "y": 900, "z": 0, "w": 1400, "d": 600, "h": 1050,
               "label": "reception", "must_have": "R04"}]}
```
- Elements use the booth-spec schema and shapes (`band`, `rounded_u`, `arc`, `profile`, `cylinder`, `cutouts`, `rot`).
- Furniture by `kit`, e.g. a meeting set = one element `{"type": "furniture", "kit": "meeting_round_4", "w": 2000, "d": 2000, "h": 820, "must_have": "R05"}`; kits: meeting_round_2/3/4, table_round, bar_table, chair, stool, plant_pot.
- `label`: text on the sketch (label each part group once, e.g. `43" TVs x4` on one TV); `label_at_mm` moves the arrow tip.
- `must_have`: checklist ID (or list); `count` for one element standing for several. The sheet ticks need vs got.
- `light` elements (spots) get yellow cones (`cone_drop_mm`, `cone_radius_mm`, `cone: false` to hide).
- Line style: solid, even, continuous lines by default (like a designer's marker sketch); `render.sketch_style: "pencil"` adds a wobble; `render.sketch_pullback` (default 1.12) and `render.sketch_rise` (default 0.27) set the framing.
- Every must-have gets a label, on the face that looks toward the open front (for a storage room: its front wall with the door, via `label_at_mm`). Parts hidden behind a wall in this view keep their label with a grey dashed arrow and "(BEHIND)". The camera is near-frontal by default (`render.sketch_side` 0.16) so both back corners show.
- In sketch renders the floor slab is sunk just below 0, so counters and walls show their base edges.
- Choose `hero_side` so the main feature wall faces the camera; hidden labels are listed on the sheet, not drawn.
