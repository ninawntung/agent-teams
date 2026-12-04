---
name: booth-form-library
description: Starter vocabulary of booth outer-structure and decoration ideas, each with a difficulty level, a cheaper version and how it is built, for the Design Consultant, Construction Consultant and Mood Image Generator.
---

Moods follow the reference image(s) Nina supplies (default, Nina 2026-11-30); do not search the library for one unless she asks. The learned library style guide (`../mood-library-learning/SKILL.md`) may only fill presentation gaps and never overrides her reference.


# Booth form library

A starting vocabulary, not a limit. The Design Consultant invents from the theme and brief; this list gives names, difficulty and cheaper versions so advice stays buildable. Levels follow the `construction-difficulty` skill. Lessons from real booths go in `Knowledge/design/` and `Knowledge/construction/`, not here.

## Three approaches (default)
- **A Safe:** fits the budget level; one clear focal point; form from stock systems.
- **B Stretch:** one signature feature one level up; everything else stays simple.
- **C Bold:** the strongest idea for the theme; state the level and a cost note.
Each approach explores an appropriate variation in form (silhouette, feature, structure) within the selected reference visual language. Preserve Nina's required overall resemblance; do not force unrelated forms merely to differentiate A/B/C.

## Form ideas
| Idea | What it looks like | Level | Cheaper version that keeps the look | How it is built |
|---|---|---|---|---|
| Stepped wall heights | walls at 2 or 3 heights, a skyline | Low | stock panels at two standard heights | system or MDF panels, standard sizes |
| Cut-out fascia / header | logo or shape cut through a header band | Low-Med | printed shape on a flat header, one cut-out window | CNC MDF or foamex on a frame, braced to walls |
| Portal frame | a big framed opening over the entrance | Med | two columns plus header on the back line only | timber or aluminium frame, ballast or wall returns |
| Angled / folded wall | wall turned 10-30 degrees, or a fold | Low | angle only the feature panel | system panels at a corner joint, a return for stability |
| Curved wall | a wall bending in plan (arc) | Med-High | faceted curve from 3-5 straight panels, or a curved print edge | bent ply or kerfed MDF on ribs; fabric on a curved frame |
| Tension fabric feature | seamless printed fabric wall or lightbox | Med | flat printed fabric frame | aluminium SEG frame, fabric with silicone edge |
| Lit header / light lines | glowing lines along edges or header | Med | LED strip in a routed channel on one feature | LED strip in aluminium profile, diffuser |
| Lightbox wall | backlit graphic panel | Med | one lightbox at eye level | SEG lightbox frame |
| Podium / plinth | raised display islands, steps | Low | one podium with the hero product | MDF boxes, laminate or paint |
| Floating shelves / niches | recessed or projecting display | Low-Med | surface-mounted shelves on a feature wall | MDF with hidden brackets, wall backing |
| Slatted / battened screen | vertical slats, texture, see-through | Med | printed slat pattern on a flat panel | timber or MDF slats on a frame |
| Arch or round opening | arch or circle through a wall | Med | printed arch on a flat panel, or one circle cut-out | CNC MDF with a frame |
| Suspended element | banner or ring above the booth | High (needs rigging) | tall freestanding totem | venue rigging only; check venue rules first |
| Double deck | second storey | High | raised platform under 300 mm | engineered structure, permits |
| Planted / natural texture | greenery, moss, wood, stone | Low-Med | artificial planters at the front corners | planters, preserved moss panels |

## Optional mood picture prompt (only when Nina requests imagery)
When Nina supplies a reference image (or picks one from a shortlist she asked for), follow AGENTS.md Library image fidelity for mood output: carry its exact path plus preserve/allowed-change lists from Design, inspect it, and supply the actual image to generation. Match its overall appearance and presentation, including composition, framing/aspect ratio, viewpoint, rendering style and lighting. These reference choices override the generic camera and finish defaults below. Apply the mood-library-reference skill (../mood-library-reference/SKILL.md) to locate the recorded reference, analyze its appearance and write reference-analysis.md before generation. Ask Nina only if authorized records do not identify an unambiguous reference. Record the actual reference inputs and exact prompt; save directly for Nina's visual review.

Fallback prompt structure when Nina requests a new concept without any reference image: subject and size -> signature feature and silhouette -> shapes -> materials -> palette hex -> lighting -> people and atmosphere -> camera (eye-level three-quarter from the aisle, 24-35 mm) -> finish (photoreal architectural visualisation). Limits as short positive facts ("single-level, under 2.5 m, open to the front"). At most one short exclusion line (no logos, no readable text).

## Recording a form in the spec
Use the `booth-spec` shape fields (`shape`, `cutouts`, `tilt`) so the drafter, modeller and renderer build it. `w, d, h` stay the element's bounding box.
