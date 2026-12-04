# Component assemblies and incremental Blender builds

Use one versioned concept/planned/as-drawn JSON as the authoritative input. These optional fields extend the existing schema; ordinary specs still work. The saved Blender cache is derived data, never a second design manifest. Stable IDs survive revisions.

## Authoring interface (frozen 2026-11-28)

```json
{
  "assemblies": [{
    "id": "A-CROWN", "label": "Outer crown assembly",
    "x": 0, "y": 0, "z": 0, "rot": 0, "tilt": 0,
    "sources": [{"image": "C:/project/Booth/00 Mood/v04/mood-1.png", "region_xywh_norm": [0.1, 0.1, 0.8, 0.3], "role": "outer crown", "evidence": "visible outline"}],
    "hidden_geometry": [{"part": "rear return", "status": "inferred", "assumption": "return follows visible front profile", "consequential": true, "resolve_by": "Construction"}]
  }],
  "elements": [{
    "id": "CROWN-FACE", "parent_id": "A-CROWN", "type": "fascia",
    "x": 0, "y": 0, "z": 3000, "w": 3000, "d": 200, "h": 600,
    "shape": {"kind": "profile", "plane": "elevation", "points": [[0,0],[3000,0],[3000,600],[2000,600],[1800,400],[0,400]]},
    "finish": "#FFFFFF", "finish_description": "satin", "label": "Stepped crown face", "must_have": []
  }, {
    "id": "CROWN-RETURN", "parent_id": "A-CROWN", "depends_on": ["CROWN-FACE"], "type": "fascia",
    "x": 2800, "y": 200, "z": 3000, "w": 200, "d": 1800, "h": 600, "finish": "#FFFFFF"
  }],
  "mood_inventory": [{"id": "M-CROWN", "part": "outer crown", "status": "kept", "assembly_id": "A-CROWN", "elements": ["CROWN-FACE","CROWN-RETURN"]}],
  "pilot_scope": {"included": ["crown", "display table"], "deferred_must_haves": [{"id": "R-example", "reason": "outside component pilot; required in full concept"}]}
}
```

The example shows fields, not project geometry or a design recommendation. Use existing `band` with few control points for curved/rounded crown returns, `profile` for stepped faces and `rounded_u` for open U-tables. One assembly may contain genuinely distinct faces/returns/insets/glow parts, each a stable element; do not replace one smooth object with arbitrary strips. Existing design moves, kits and materials remain supported.

- `assemblies` contains non-rendered group records. Assembly and element IDs share one unique namespace. `parent_id` is **transform parenting**, not just a label: x/y/z are millimetres local to the parent; `rot` is local Z degrees, `tilt` is local negative-X degrees; optional `scale: [sx,sy,sz]` is positive. World matrix = parent × translation × rotation-Z × tilt-negative-X × scale. Without parent, transforms are world-relative as before. Builder resolves world matrices without creating Blender Empty hierarchies. A parent can be an assembly or an element. Parent transforms affect descendants; no automatic geometry fitting or resizing occurs.
- `depends_on: [id]` is invalidation/provenance only, not a geometric constraint solver. Changing a named source record rebuilds the dependent from its own supplied parameters. Dependencies and parenting must form a DAG; missing IDs/cycles fail before output. Parent geometry rebuild conservatively rebuilds child geometry; transform-only parenting preserves mesh unless an explicit dependency also changed.
- `instance_of: "TABLE-1"` names another element and shares its mesh with a distinct object/ID. Geometry fields are inherited; repeat fields must match. Position, parent and materials are independent. Linked instances with boolean `cutouts` are rejected in this bounded version; use independent elements. Ordinary identical elements are not automatically deduplicated; opt into linked meshes explicitly.
- `sources` can appear on assemblies, elements or mood-inventory entries. `image` is an exact path; `region_xywh_norm` is image-space x/y/width/height in 0..1; `role`/`evidence` identify borrowed visible character. Source images are fingerprinted for invalidation, not converted into geometry by the builder.
- `hidden_geometry` records `part`, `status: visible|inferred|unresolved`, `assumption`, `consequential` and `resolve_by`. Unknown rear/side/support depth must remain an assumption, never evidence from the mood. Construction checks consequential support/buildability assumptions; unresolved items are listed for Nina. This is not structural analysis. Materials remain existing `finish`, `finish_faces`, `finish_description` and geometry remains existing `shape`/size fields.
- `expected_bbox_mm: [xmin,ymin,zmin,xmax,ymax,zmax]` optionally supplies exact expected world extents. Readback uses evaluated mesh vertices after `--extra`, including rotation/tilt and modifiers. Rotated shaped objects otherwise check containment in the transformed design envelope; boxes and ordinary unrotated elements check exact extents. Reports name the check type. Tight fit for a rotated curved part needs Design's explicit expected extents or manual dimensional resolution, not a false exact claim.
- Keep the existing inventory `elements` list populated even when `assembly_id` is present. Keep labels, must-have IDs and source-linked class obligations. `pilot_scope` lists included components and every deferred must-have explicitly. A component pilot never stands in for the complete concept.

## Scene-only studies (default for exploratory shell work)

Direct frozen Design brief -> Blender-owned derived `study-input.json` in a versioned study folder; retain stable IDs/dimensions/sources/assumptions and `study_brief` path/version, `status: "study"`. It is not a competing official spec. Run the existing command below with `--scene-only` instead of `--draft` (and the derived input path). This saves editable `.blend` plus one machine readback, preserving scene cameras/materials/lights, with no images, GLB or Markdown report. `--scene-only` requires concept mode and cannot combine with `--draft`. Reopen the saved native scene and make brief requested-component/bounds/targeted obvious-intersection checks. Use immutable versions and optional `--resume`; same Blender agent handles bounded technical revisions. Design only for intent changes; Construction only for new material feasibility issues. Normal full checks remain unchanged.

## Commands (Blender Render)

```powershell
python Dashboard/check_connections.py --apps blender_headless --by blender_render
& 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe' --background --factory-startup --python-exit-code 1 --python '.agents/skills/blender-booth-render/build_booth.py' -- --spec '<project>/Booth/02 Plan/concepts/vNN/concept.json' --out '<project>/Booth/00 Preview' --mode concept --version vNN --draft
```

`--draft` uses one hero PNG (960 px wide, 24 samples unless overridden), `.blend` and reports. It skips front/top, GLB, compare images and sketch/match sheets. It is explicitly **not a full G3 gate package**. It uses the same hero/material/light setup as a normal concept. Supply `render.hero_camera_mm`, `hero_target_mm`, `lens_mm` and `aspect` to lock framing across geometry changes. Without an explicit hero, the automatic camera reframes changed extents.

For the next immutable version, add `--resume '<prior saved .blend>'`; never overwrite that file or output version. Omit `--draft` for the normal full G3 package and match loop. `--resume` also works for model/render, although a mode change conservatively triggers a full rebuild. No engine/model defaults are changed.

The report lists reused/rebuilt/transform-updated/material-updated/retired IDs, linked sources, build tokens, timings and the invalidation reason. Geometry cache reuse is selective; stage, cameras and lights are regenerated each run from the same spec to avoid stale dependent lighting. No claim of selective environment reuse. Source image changes, builder/runtime/Blender changes, render settings, mode or footprint changes force a full rebuild. Any current or prior `--extra` script forces full rebuilding; its evaluated changes are still checked afterwards. Changed artwork hashes update materials. Unknown/legacy scenes without a cache fall back to full build. No speed estimate is promised.

Design owns decomposition, visible/inferred/unresolved evidence and fit; Construction owns feasibility advice; Planner serializes normal complete concept/planned specs; for studies Blender derives its own input from Design; Blender owns actual model assembly and incremental saves. Agent Upgrade owns these helpers. Nina retains visual QC and gates. Full source-linked requirements, construction review, technical match loop, CAD checks and release remain mandatory at normal stages.
