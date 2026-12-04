# Full-library design learning

Current detailed design knowledge: **1,566/1,566 confirmed images, 392/392 sheets** independently inspected on 2026-11-26. No missing or completely unreadable sources. Fine detail remains limited by the small reference views.

- [Synthesis](synthesis.md): reusable form, layout, palette, display and atmosphere patterns with source IDs across the collection.
- [Per-image records](records.jsonl): observation, lesson, tags, uncertainty, exact source ID and SHA-256 for every image.
- [Retrieval index](retrieval-index.json): visible design tags mapped to source IDs.
- [Coverage](coverage.json): exact reviewed IDs and inspected sheets.
- [Progress](progress.json): completed checkpoint.

Source resolution: `References/booth-library/full-learning-r1/manifest.json`. Batch `notes-*.json` files preserve authored observations in learning-number order; `compile.py` rebuilds the machine-readable outputs. This is reference learning, not creative QC, construction advice, or a new booth design. The earlier [12-image pilot](../booth-library-first-sample.md) is historical.
