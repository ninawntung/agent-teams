---
name: autocad-presentation-language
description: Traditional Chinese for Hong Kong customer-facing AutoCAD presentations
roles: all
type: preference
updated: 2026-12-02
---

Default customer-facing AutoCAD presentation sheets and exported PDFs to Traditional Chinese with Hong Kong terminology: sheet titles, notes, legends and dimension-label wording. Follow an explicit project-specific language override from Nina.

This concerns presentation content, not the AutoCAD interface. Preserve stable element IDs, XDATA, file paths, source keys and internal logs; do not translate identifiers or change application language/settings to satisfy it.

Show the full intended left/right views on each A3 sheet. Avoid text overlaps; separate dimension lines from object/frame outlines with legible spacing. Make view borders nonplotting or hidden as suitable. Adapt spacing to the sheet and scale. Nina owns visual review; verify reported defects without adding routine AI visual QC.

Source: Nina, 2026-12-02, clarified the Hong Kong customer presentation language, then confirmed the corrected presentation settings: "ok, please update and memorize the setting". Settings acceptance does not imply drawing-gate approval or acceptance of unresolved geometry.


CAD filing default (Nina, 2026-12-02): save each revision's DWG, DXF and presentation PDF together in Booth/03 CAD/vNN/ (v01, v02, ...), with supporting records in _support and superseded/failed artifacts in _archive within that version. Preserve filenames and IDs, active saves and user edits. When reorganizing authorized CAD files, record old/new paths and verify hashes; update authoritative pointers and dependent checks. This does not authorize blanket restructuring of other project folders.


Readability edits must preserve necessary dimensions, identities and specification information. Never hide or remove necessary information simply to eliminate overlap. Relocate annotations, use dimension tiers or leaders, enlarge details or add sheets. Hidden originals may remain as archive only when their useful content is represented visibly in an appropriate view. Reconcile old-to-new visible annotation coverage and explicitly correct inaccurate prior datum values, identifying the corrected information. Do not impose fixed sheet/dimension counts or routine AI visual QC; Nina owns visual review, and requested defect verification remains targeted.

Source: Nina, 2026-12-02: "處理文字重疊 does not mean you don't provide the information ... need to keep information, but present in readable format".
