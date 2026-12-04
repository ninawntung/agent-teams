---
name: editable-svg-reconstruction
description: Reconstruct concept artwork into an editable SVG with named vector groups and selectable text.
---
Use the source image dimensions and aspect ratio for the SVG viewBox. Inspect the concept and use meaningful groups in stacking order. Rebuild graphic elements with editable paths or primitives, distinct fills and strokes. Recreate ordinary wording with text/tspan and preserve font, colour and alignment. Flag unreadable wording or missing fonts. Keep original official identities as supplied assets.
For photographic or textured content, default to embedded images within clearly named groups. Disclose this choice. When Nina asks for all-vector artwork, reconstruct suitable elements and resolve any identity or photo fidelity tradeoff before approximating them. Remove baked duplicates of separated text and graphics. Make the delivered SVG portable with embedded local raster assets.
Save directly. Parse the saved XML and check dimensions, group structure, actual vector objects, live text where expected and image references. Report the saved path and any reconstructed or raster areas. Nina handles visual QC.
