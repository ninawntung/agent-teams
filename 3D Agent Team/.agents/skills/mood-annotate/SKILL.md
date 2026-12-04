---
name: mood-annotate
description: Annotated mood sheet - Design's parts-and-light map drawn on the chosen mood image itself (numbered outlines, what glows, where hidden light lands, proportions as ratios), made before any coordinates.
---

# Annotated mood sheet (stage 4, Design Consultant)

Nina 2026-11-27: like a designer's annotated concept sketch, but drawn on the actual chosen mood, so nothing is invented. It is the visual form of the mood inventory and the source for every size, light and ratio that follows.

## Steps
1. Open the chosen mood at full resolution (not a small preview).
2. Write `<project>/Booth/00 Mood/vNN/mood-annotations.json` (format in the script header): one entry per visible part, same IDs as the mood inventory.
   - `kind`: `part` (object outline), `glow` (surface glows itself, e.g. neon tube), `wash` (where hidden light lands, e.g. cyan on the wall under a cove), `lightbox`, `screen`.
   - `box` [x0, y0, x1, y1] or `poly` [[x, y], ...] in image pixels or 0-1 fractions; trace the real outline (wavy edges as a polygon, not a box).
   - `colour` (hex picked from the mood), `material`, `size` (approximate), `light` (which surface glows, colour, where the light falls), `ratio`, `note`.
   - `ratios`: the proportions that make the look, e.g. "green tube about 1/3 of blade width, wider than the water channel", "band at the housing about 2x its height at the right end".
   - Mark hall or stage backdrop (dark hall void, studio) as `part` with "backdrop, not booth".
3. Run `python .agents/skills/mood-annotate/annotate_mood.py "<...>/mood-annotations.json"`; it writes `mood-annotated.png` next to it.
4. Look at the sheet once (small) to check every outline sits on its part; fix and rerun if not.
5. Only then write dimensions: every size and light in the fitted design follows the sheet's ratios and light notes. The Planner puts the sheet path in concept.json as `mood_annotated`.

## Rules
- Never regenerate or redraw the mood; annotate the original.
- Every visible part and every light effect gets an entry; light is described as source (glows itself) or effect (wash), never only as "glowing".
- Proportions are ratios between neighbouring parts, read from the image; metres come later from the brief and size guide.
- Blender's concept render writes `<id>-sketch.png` (line drawing, hero camera) and `<id>-sketch-compare.png` (this sheet left, sketch right) for the silhouette check.

## Component evidence after G2

Map inventory parts to stable assemblies/elements, recording actual source image regions and provenance. Distinguish visible evidence from inferred or unresolved rear/side/support geometry; identify consequential assumptions for Construction. Use the optional fields in `../blender-booth-render/component-guide.md` in the existing spec, without a competing manifest. Annotation is design evidence, not proof of hidden dimensions or construction feasibility.
