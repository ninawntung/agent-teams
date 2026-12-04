---
name: booth-design-moves
description: Ready-made design-move generators (wrap frame, slanted panel, slats, stepped fascia, canopy, floor-to-wall stripe, band) that Design combines by name to build a booth's look at real size, plus how to read the moves from a chosen mood.
---

# Booth design moves (Nina 2026-11-27)

Design touch comes from a few strong structural moves, not from boxes with decoration (Nina's purple example: a wrap frame with a leaning leg and overhang, stacked slats, a floor-to-wall stripe, one accent colour). Design does not draw these freehand: it **names the move and sets its parameters**; Blender (`build_booth.py`) builds it cleanly. Example spec: `Knowledge/design/design-moves-example/M1.json` with its sketch and clay render.

## Moves (element `shape.kind`; the element bbox x, y, z, w, d, h holds the whole move)
| kind | What it is | Parameters (mm unless noted) | Typical values on a 6 m front |
|---|---|---|---|
| `wrap_frame` | Thick frame from the floor, over the top and down (inverted U), rounded top corners; legs may lean; top may cantilever forward | `band` (frame width), `corner_radius`, `slant_left_mm`, `slant_right_mm` (top of leg moves inward), `overhang` (front cantilever, inside d) | band 400-600, radius 500-900, slant 0-600, overhang 0-500, d 600-1000, h 3500-4300 |
| `slanted_panel` | Leaning leg, divider or panel (parallelogram in elevation) | `lean_mm` (top shift along x; negative leans left) | w 600-1200, lean 300-700, d 200-400 |
| `slats` | Stack of horizontal fins over the element height | `count`, `thickness`, `step_x`, `step_y` (each fin shifts for a stepped or wave effect), `round_ends` | count 3-6, thickness 80-150, pitch 150-300 |
| `stepped_fascia` | Layered header bars (same generator as slats, used high up) | as slats, usually `count` 2-4 and `step_x` 100-200 | h 400-700 |
| `canopy` | Cantilever header: full thickness at the back, thinner at the front edge | `front` (front-edge thickness) | d 800-1500, h 300-600, front about 1/3 of h |
| `stripe_l` | Floor-to-wall stripe: ribbon along the floor that turns up the back wall | `floor_thickness`, `wall_thickness` | w 500-900, d to the back wall, h wall height |
| `band` | Curved fascia or crown band following a plan path, smooth edges through 3-5 control points | see booth-spec | depth 600-1200 |
Plus furniture `kit`s and the booth-spec shapes (`rounded_u`, `arc`, `profile`, `cylinder`, cutouts).

## How to use
1. **From the mood** (after G2): list the moves you see, e.g. "wrap frame, right leg leaning ~10 deg, ~400 mm overhang; 4 rounded slats at the meeting zone; stripe from the entrance up the back wall". Read sizes as ratios from the annotated mood sheet, then convert with the brief's size.
2. One **main move** (the frame, band or canopy) carries the booth; add 1-3 **support moves** (slats, stripe, leaning leg, stepped fascia). More than 4 moves usually reads as clutter.
3. **Moves organise the booth:** a leaning leg divides zones, slats screen the meeting area, a stripe leads visitors to the main wall, the frame holds the logo. Must-haves sit inside the moves (panels between legs, TVs in the frame's bays, counter under the overhang).
4. **One accent:** moves that carry colour (slats, stripe, counter front) share one accent; the main frame is usually the base colour.
5. Connect: every move touches the walls, floor or another move (the One structure check flags gaps).
6. Name the moves in `design_features` and the mood inventory so the match loop and Nina can trace them.

## Match loop (stage 7, automatic)
The concept render writes `<id>-match-overlay.png` and a **mood match** score (outline kept, chance-corrected; >= 0.55 good). Red lines are 3D outlines the mood does not have; read them with the compare image. First align the hero camera with the mood, then adjust move parameters (slant, overhang, band, counts, positions). Up to 2 correction rounds, then Nina sees it at G3 with the score.
