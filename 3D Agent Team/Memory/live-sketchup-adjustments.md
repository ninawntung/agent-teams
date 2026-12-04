---
name: live-sketchup-adjustments
description: Preserve live SketchUp edits and clean redundant seams precisely
roles: all
type: preference
updated: 2026-12-01
---

Use one continuing owning role for authorized small live adjustments. Preserve unsaved edits/transforms; no default rebuild/reload. Follow Nina's save/backup direction, including same-version saves.

Separate runtime ping, short readback, bounded undoable edits, targeted readback, save/confirmation, then filesystem record synchronization/export. Complete record alignment before completion. Keep Ruby simple. After lost responses, resolve the pending call and inspect actual state before retrying; failed recovery goes to Agent Upgrade. Listening ports alone prove no runtime response. Ownership and gates remain unchanged.

Seam cleanup: inspect nested entities in world coordinates and duplicate/coplanar boundaries. Include edges crossing the target range, not only wholly contained edges. Split at the boundary; hide/dissolve only redundant segments with faces intact. Preserve opening perimeters and outer walls; never blanket-hide by style.

When Nina reports a visible failure, verify that exact region before/after at the same camera; hidden-edge counts alone prove no fix. This is requested defect verification, not routine visual QC.

Source: Nina-approved live adjustment and seam-cleanup procedures, 2026-12-01.
