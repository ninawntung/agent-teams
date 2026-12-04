---
name: booth-reference-shortlist
description: Find initial booth directions or optional targeted refinement references, and write a G1 shortlist when search is needed; also the tag vocabulary for References/booth-library/tags.json.
---

# Reference shortlist (stage 2, gate G1)

Owner of the shortlist files: Design Consultant. Owner of `tags.json`: Reference Agent. Helper scripts: Agent Upgrade.

## Choose the search mode

Follow AGENTS.md Reference and mood modes. Initial library search is optional when Nina supplies suitable references: record her source choice and scope directly, without treating it as G2 approval. Optional refinement searches target structure, furniture, materials or lighting after a mood exists; retain its theme/base layout unless Nina changes them. Skip refinement if the mood works. Design can source these details; Nina need not find them.

## Initial search (Design Consultant)
1. Read the brief: booth type (inline 1 open side / corner 2 / peninsula 3 / island 4), size, theme, palette direction, must-haves.
2. See ranked candidates (text only):
   ```
   python .agents/skills/booth-reference-shortlist/scripts/shortlist.py --type <inline|corner|peninsula|island> --front <front width mm> --keywords "<theme and form words>" [--palette "#hex,#hex"] --candidates 30
   ```
   Always pass `--front` (the brief's front width, e.g. 6000). It scores similar-size references higher and marks larger or smaller ones with a size warning ("needs a shrink plan"). A striking larger reference may stay on the sheet, but the warning must stay visible for Nina.
   Keywords that score best: style words (curved, angular, portal, ribs, canopy, tower, two_storey, light_lines, timber, classical, truss, themed), colour words (blue, green, red, orange, pink, white, black, brown) and feature words from the design notes (rounded-portal, nested-frames, light-lines ...).
3. Look at the top candidates small (contact sheet or 240 px thumbs). Drop near-duplicates, unreadable images and any that only work because of another client's logo. Keep a spread: 6-9 images with different signature ideas, same booth type first. A corner or peninsula reference may be included when its signature feature clearly adapts to the brief's open sides; say how.
4. Write the sheet with your final ids in order:
   ```
   python .agents/skills/booth-reference-shortlist/scripts/shortlist.py --type <...> --keywords "<...>" --pick id1,id2,... --out "<project>/Booth/00 Mood/vNN"
   ```
   It writes `references-shortlist.md` (table with paths), `references-shortlist.html` (large images for Nina) and `references-shortlist.jpg` (numbered contact sheet). Add one line per image to the .md if the automatic "why" is thin.
5. Stop for **G1**, unless Nina already supplied/selected the sources or explicitly enabled G1 autopilot. Write `references-selected.md`: paths, selection evidence, intended scope, compact borrow/reinvent/preserve/replace, image-to-component mapping and superseded instructions. Inspiration is default; selected-feature or close adaptation follows Nina. Preserve dominant character within the assigned scope, never source identity/artwork. Record direction count and goals/axes; one reference may support two genuinely distinct explorations, never compulsory duplication.
6. Write a shrink plan when the source is larger: state which characteristic elements survive and in what relative proportions/count, within brief footprint and height. Do not write fitted coordinates before G2. Name the viewpoint and request Blender's size guide (`build_booth.py --mode massing --booth WxDxH --open <sides> --view <viewpoint> --out "<project>/Booth/00 Preview/guides" --version vNN`). The guide is required; its order/role is mapped explicitly in each image call, not fixed to an image number. It approximates mood proportions; the scaled model later validates exact fit.
7. Moods show only the feature, reception, meeting area and main screen; place the remaining must-haves at stage 4 at real size.

## Optional refinement search

Search only the requested component or effect, using tags and authorized sources. Inspect new candidate images, then assign each selected source to the intended component and scope in a compact revision request. A whole exterior reference controls the whole exterior; retire conflicting preservation rules. Send the ready handoff to Mood for one ordinary revision; reuse unchanged brief/analysis. Follow G2, with no new mandatory gate or unsolicited visual QC.

## Tags (Reference Agent)
- `References/booth-library/tags.json` is built by `scripts/build_tags.py` from `images.json`, the design learning records, `booth-type-visual-*.json` (visual booth-type pass) and optional `tags-overrides.json`.
- Booth type was judged from 240 px thumbnails (2026-11-27): island 709, corner 573, inline 85, peninsula 3, unclear 196. Correct a wrong type by adding `{"<id>": {"booth_type": "corner"}}` to `tags-overrides.json` and re-running `build_tags.py`; never edit tags.json by hand.
- For new library images: add the image through the usual Reference Agent intake, add its booth type in a new dated `booth-type-visual-YYYY-MM-DD.json` (`{"types": {"<id>": "inline"}}`) and re-run `build_tags.py`.
- Size class (2026-11-27, inline/corner/peninsula only, from `booth-size-visual-*.json`): compact about 6-8 m front (80), medium about 9-12 m (405), large 12 m+ or many bays (176); islands unrated. Approximate, from thumbnails.
- Vocabulary: `size_class` compact/medium/large/unrated; `booth_type` inline/corner/peninsula/island/unclear; `style` and `colour_family` as listed in tags.json; `background` dark/mid/pale from the image border.

## Limits
Tags are search aids, not facts about built projects: dimensions, materials, costs and construction are never inferred from a library image. Only 85 inline examples exist, so inline briefs often need a corner reference adapted to one open side.
