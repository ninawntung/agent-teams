---
name: excel-records-workbook-house-style
description: Nina's house style for any checklist/tracker workbook; apply via native Excel when checkboxes exist
roles: excel_records
type: preference
updated: 2026-11-24
---

Format every new or restyled checklist workbook in Nina's house style. Use a navy (24445C) merged title band. Add a pale summary row with label/value formulas (total amount, item count, and ticked counts such as "0 / 5"), then a grey italic how-to line. The table gets one light banded style with a navy bold header. Fit columns to their content and keep rows compact (about 30–35 pt, with notes at 9 pt wrapped). Bold the key name and amount, right-align amounts, and centre dates and checkboxes. Freeze the header and key columns, turn gridlines off, and set landscape fit-to-width printing with a repeating header.
**Why:** Nina found the plain Codex-built finance checklist dull and hard to follow, then approved this layout (2026-11-24) for future workbooks.
**How to apply:** Adapt the columns to each workbook. Keep project rules: checkboxes stay colour-free unless Nina says otherwise. Back up first and compare data before and after. When a workbook has native cell checkboxes, restyle through Excel itself (pywin32), never openpyxl, which drops them.
