---
name: mood-library-learning
description: Learn reusable mood-image presentation rules from the team's booth image library in a tracked one-time pass, save a compact mood style guide, and reuse it for future mood generation without repeated full-library inspection.
---

# Mood library learning and reuse

Owner: Mood Image Generator. Nina requested learning from the whole 1500+ booth image library and consolidating the findings into this role's reusable guidance. This means saved visual knowledge, not model training. The learned guide supplies presentation clauses for the active AGENTS.md workflow. Every mood still uses selected image references and the Blender size guide under mood-library-reference; learned knowledge never substitutes for these inputs.

## One-time learning pass

Use the authorized shared library at References/booth-library/. Read result.json, progress.json and catalogue/index.html to establish the current retained set. At setup, records report 1,566 retained booth images and 166 uncertain images; verify the current count, do not hardcode completion against this historical count. Use existing catalogue/contact sheets and source mappings. Older full-learning-r1 records may include images subsequently excluded: reconcile with the retained set. Do not count deleted/non-booth or uncertain images as confirmed booth references. Keep reference indexes and source files read-only; Reference Agent owns them.

Visually inspect every retained image in batches using readable contact sheets. Use existing previews where sufficient, and zoom individual examples only when needed to distinguish their characteristics. Small views must still be legible; merely opening a dense sheet does not establish inspection of every tile. Do not infer appearance from filenames, metadata or other agents' notes alone. Prior consultant notes can guide attention but are not Mood's own visual coverage. Do not generate new artwork during learning.

Save progress under Knowledge/mood/ with one source ID/path and content hash (when available), batch, inspection status and concise visual tags per retained image. Use explicit pending, inspected, unreadable and excluded states. Checkpoint after each batch so later runs resume only unfinished work. Never label the entire library learned while items remain pending or unreadable; report coverage counts and limitations.

Analyze visible presentation patterns: composition and framing, viewpoint and relative scale, background/context, realistic versus stylized finish, material treatment, lighting/shadows, colour relationships, detail density, people and display props, and focal hierarchy. Separate presentation rules from booth-specific design choices; never infer engineering or dimensions from photographs. Do not copy client identities, slogans or artwork into shared knowledge.

## Consolidate into reusable role knowledge

Write Knowledge/mood/README.md as a short index and Knowledge/mood/style-guide.md as a compact, actionable guide (target 500-1000 words). Include:

- Shared visual characteristics supported by inspected examples, with representative source IDs.
- Distinct style families where the collection differs; do not flatten contradictory references into one generic look.
- Prompt-ready presentation rules for camera/framing, lighting, surfaces, background, detail and atmosphere.
- A small representative-image shortlist for each family, with source paths and reasons.
- How to choose a family consistent with the approved design brief, without changing palette, geometry or budget intent.
- Coverage, uncertainty and what needs Nina's direction; distinguish observations from proposed defaults.

Store batch observations and coverage separately (coverage.json and batches/); do not load them wholesale for everyday generation. Every broad conclusion must be traceable to inspected sources. Finish with counts, paths and clear completion or partial status. Nina owns creative direction and output visual review; library study is not an output-QC pass.

## Everyday mood generation

Read the compact style guide and frozen current handoff. Apply its relevant presentation family and record that family in mood-sheet.md. Follow mood-library-reference for actual selected image inputs, size guide, source scope and revisions. Reuse unchanged analysis by source version/hash; inspect new or changed images as needed. No repeat full-library scan or re-interpretation of Design's direction.

If the guide is still incomplete, state that limitation and use only documented learned patterns; do not claim full-library knowledge. When library content changes, inspect only new/changed items and revise affected conclusions. Revisit unchanged examples only for an unresolved question or Nina's correction. Preserve prior knowledge versions and source images. Save generated moods directly for Nina's review with normal format/dimension checks; no automatic visual-QC loop is introduced.
