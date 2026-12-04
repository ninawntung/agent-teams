---
name: booth-review
description: How agents ask each other for help and review each other's work - request, review and response file formats, verdicts and the round limit.
---

# Booth review

Study routing: Coordinator -> Design compact frozen brief -> Blender directly; no Planner serialization/revision relay. Same Blender agent handles bounded technical fixes; Design handles intent changes. Construction only for genuinely new material feasibility issues; reuse prior assumptions. Default output editable .blend only, brief native reopen/bounds/components/targeted intersection checks and minimal records. Normal review rules below apply to full delivery; see AGENTS.md Fast exploratory Blender studies.

All files go in `<project>/Booth/Reviews/`. Stages: `brief`, `advice`, `preview`, `mood`, `plan`, `cad`, `model`, `revit`, `render`. The dashboard shows `cad-spec_check-*` as 10 2D check and `render-*` reviews as 13 Render QC.

## Request: `<stage>-<from>-to-<to>-r<n>-request.md`
```
# Request: <stage> r<n> - <from> to <to>
Files: <exact paths>
Question: <what you need: feasibility, difficulty level, palette, QC, similar booths ...>
Constraints: <budget level, venue rules, deadline>
```

## Compact mood revision request

For clear local changes, Coordinator sends Mood: exact target/input/output versions, `change`, `preserve`, `reference scope / image-to-component mapping`, `supersedes`, output count (ordinary revision: one). This is an execution request, not a QC verdict. Architectural/new-style/conflicting/ambiguous changes go through Design, which adds compact borrow/reinvent/preserve/replace and retires conflicting old rules. Reuse verified brief and unchanged analysis; start generation when the handoff is ready, then complete routine logs with shared-writer coordination. AGENTS.md Reference and mood modes is authoritative.

## Review: `<stage>-<reviewer>-r<n>.md`
```
# Review: <stage> r<n> - <reviewer>
Verdict: PASS | REVISE | BLOCKED
Checked: <files and versions>
Difficulty: Low | Medium | High        (Construction Consultant only)
Scores: lighting 4, materials 3 ...    (Rendering Consultant only)

## Required changes
1. [W1] Problem: 3000 mm free-standing wall, 100 mm thick, no return. Fix: add 600 mm return at x=0. Dimension: 600 x 100.
2. [G1] design-intent: ... (routes to Planner)

## Suggestions (optional, not required for PASS)
- ...
```
- **PASS**: no required changes. **REVISE**: at least one required change. **BLOCKED**: cannot review (missing file, no connection, unclear brief); say what is needed.
- Every required change names the element or graphic id, the problem, the fix and any dimension.
- Tag a change `design-intent` when it alters size, layout zoning, theme or palette; the owner sends it to the Planner instead of applying it.

## Automatic review: `cad-spec_check-r<n>.md`
Stage 10 is written by `python Dashboard/spec_check.py "<project_path>"` (the Coordinator runs it; the AutoCAD Drafter self-checks with `--dry-run`). Same format and verdicts; it compares the as-drawn spec with the planned spec, checks venue height, footprint bounds, drawing ids and plan outlines. Never edit it by hand; fix the drawing and run it again (next round).

## Response: `<stage>-<owner>-r<n>-response.md`
One line per numbered change: `1. done - return added, 600 x 100 at x=0` or `2. sent to Planner - design-intent`. For ordinary review stages, request round n+1. For the stage 5 construction check, Design records the applied changes and hands the fitted concept to Planner for the concept spec and the Blender concept render without requesting another Construction round; unresolved items go to Nina.

## Limits
Stage 5 advice has one consolidated Construction response to Design's concepts, followed by one Design adjustment pass. Construction supplies practical solutions and dimensions that preserve the design; major conflicts go to Nina. No routine post-preview construction review. Other review stages allow at most 3 rounds. After the third REVISE the Coordinator gives Nina the open items and options. A reviewer never edits the reviewed file; the owner never passes its own work.

Concept render requests follow the same names (`preview-planner-to-blender_render-r<n>-request.md`). Nina's G1 and G2 picks are recorded by Design in `Booth/00 Mood/vNN/references-selected.md` and `mood-selected.md`, and her G3 notes in `preview-design_consultant-r<n>.md`; these record her choice and exact source versions and are not independent reviews or automatic PASS. No unsolicited visual-QC loop.
