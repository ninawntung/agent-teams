---
name: autocad-omnibridge
description: Draw, read back and save booth drawings in full AutoCAD through OmniBridge with few calls and text readback.
---

# AutoCAD through OmniBridge

- **Connection:** full AutoCAD only (not LT). MCP tools: `cad_apps`, `cad_skill`, `cad_read`, `cad_modify`, `cad_screenshot`. If they are not loaded in the session, the CLI works the same: `omnibridge run autocad "<python>"` (read-only) and `omnibridge run autocad --modify "<python>"`.
- **Script names available:** `app`, `acad`, `doc`, `ms` (model space), `doubles`, `point`, `ints`, `variants`, `objects`, `command`, `wait_idle`, `entities`. The last expression is returned as the result.
- **Before drawing:** check `app.Documents.Count`, `doc.Name`, `doc.FullName` (empty means unsaved), units `doc.GetVariable('INSUNITS')` (4 = mm) and existing layers. If no drawing is open, AutoCAD is on the Start tab: ask Nina to open or create one. If AutoCAD is busy, ask Nina to press Esc.
- **Helpers (use them, do not rewrite them):** start every script with
  ```python
  exec(open(r"C:\Users\YOUR-NAME\Desktop\agent-teams\3D Agent Team\.agents\skills\autocad-omnibridge\booth_helpers.py", encoding="utf-8").read())
  B = make_booth(doc=doc, ms=ms, point=point, doubles=doubles, ints=ints, variants=variants)
  ```
  Then `B.setup()` (mm units, BOOTH-* layers, BOOTH text style, BOOTH-MM dim style, BOOTH_ID xdata), `B.rect(x1,y1,x2,y2,layer,eid,view)`, `B.poly`, `B.line`, `B.circ`, `B.txt`, `B.mtxt`, `B.dim(x1,y1,x2,y2,lx,ly,vert)`, `B.readback()` (counts per layer, tagged ids, extents, warnings) and `B.save(dwg_path)` (DWG + DXF, back to DWG). Each call starts fresh, so load them in every call. Your script holds only the coordinates from the build script, not helper code.
- **Split the drawing into 3-4 medium calls**, not one huge script: (1) setup + readback, (2) plan view, (3) elevations and dimensions, (4) save + readback. End each with `B.show()` (zoom extents + regen, so Nina watches the drawing grow view by view in AutoCAD) and `result = B.readback()`, and check it before the next call. AutoCAD repaints only when a call ends, so one huge call shows nothing until the end. Write each call's script straight from the build script; do not plan the whole drawing in one long reasoning pass. A failed call then loses one view, not the whole drawing.
- **No `command()` for system variables or dimension settings.** A prompt that does not accept the answer (for example `DIMBLK` with `_ARCHTICK`) waits for input and hangs the call until Nina presses Esc. `SetVariable("DIMBLK", ...)` raises an error too. `B.dim()` sets architectural ticks on each dimension instead. Use `command()` only when the object model has no way to do it, and supply every answer in the string.
- **Shaped elements** (booth-spec `shape`, `cutouts`, `tilt`): arcs in plan as `B.poly` points every 5-10 degrees along the curve (`B.poly` has no bulge option), profiles and cut-outs as closed polylines in elevation, each tagged with the element id; the bounding box still matches `x, y, w, d, h`.
- **Readback:** return areas, lengths, bounding boxes (`GetBoundingBox`) and counts per layer as text. Use `cad_screenshot` only when Nina asks to see it or a layout question cannot be answered in text.
- **Saving:** save the master as `Booth/03 CAD/vNN/<project>-booth-vNN.dwg` with `doc.SaveAs(path)`; export a DXF beside it with `doc.SaveAs(dxf_path, 61)` (AutoCAD 2018 DXF) and then re-open or SaveAs back to the DWG so the master stays the DWG. Verify both files exist and their sizes.
- **Safety:** scripts are not sandboxed. Work on the project copy, back up an existing master before changing it, never delete entities you did not create unless a review change says so.

## Customer presentation defaults (Nina, 2026-12-02)

Use Traditional Chinese with Hong Kong terminology for customer-facing sheet/PDF titles, notes, legends and dimension-label wording unless Nina explicitly overrides the project language. Preserve stable IDs, XDATA, paths, source keys and internal logs; this preference does not change the AutoCAD interface or settings. See [shared language memory](../../../Memory/autocad-presentation-language.md).

For paper-space presentations, retain the overall paper-space viewport and manage the separate floating model viewports independently; do not remove the overall viewport while replacing floating views. When Nina reports an empty or incorrect left/right view, check the actual displayed model content, orientation and viewport framing for that view, then verify the reported defect in the saved/exported result. This is targeted defect verification, not a routine visual-QC pass.

Place dimension lines and annotation text with clear separation from geometry and sheet/viewport borders. Choose offsets and spacing for the drawing scale and text size; do not reuse a universal exact offset. Resolve overlapping text, dimension lines and box borders in the affected region while preserving measured values.

Nina confirmed these presentation settings on 2026-12-02 ("ok, please update and memorize the setting"): show the full intended left/right views on each A3 sheet, avoid text overlaps, and make view borders nonplotting or hidden as suitable. Keep dimension lines offset from object/frame outlines with legible spacing. A working paper-space example used horizontal/vertical offsets of 7/4 mm, a 0.7 mm text gap and a 1 mm extension gap; these are examples, not universal requirements. Adapt them to sheet size, scale and text. Nina remains visual-review owner; this settings confirmation is not G4 approval or acceptance of unresolved geometry.


**Information preservation (Nina, 2026-12-02):** Readability edits must preserve necessary dimensions, identities and specification information. Never hide or remove necessary information simply to eliminate overlap. Relocate annotations, use dimension tiers or leaders, enlarge details or add sheets. Hidden originals may remain as archive only when their useful content is represented visibly in an appropriate view. Reconcile old-to-new visible annotation coverage and explicitly correct inaccurate prior datum values, identifying the corrected information. Do not impose fixed sheet/dimension counts or routine AI visual QC; Nina owns visual review, and requested defect verification remains targeted.

## CAD version folders (Nina, 2026-12-02)

Keep each revision's DWG, DXF and presentation PDF together under `Booth/03 CAD/vNN/` (`v01`, `v02`, ...). Keep support scripts, readbacks and path mappings in that version's `_support/`, and superseded/failed artifacts in `_archive/`. Preserve existing filenames, stable IDs, active saves and intervening edits. For an authorized reorganization, verify content hashes before/after, keep an old-to-new path mapping, and synchronize the CAD master index, as-drawn drawing path and affected scripts. Do not restructure unrelated project folders. `Dashboard/spec_check.py` follows declared current CAD paths, or discovers direct version deliverables with numeric ordering and legacy root fallback; a missing declared source blocks the drawing check instead of silently using an older file.
