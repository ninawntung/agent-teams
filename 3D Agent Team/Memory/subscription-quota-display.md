---
name: subscription-quota-display
description: Show task time and real subscription allowance snapshots in dashboard history
roles: all
type: preference
updated: 2026-12-02
---

Nina wants dashboard request history to show Hong Kong task/observation start and end times, elapsed span and actual subscription allowance percentages, replacing token-share/cost as the default display. Elapsed time includes waiting and is not active compute time.

Use only actual rate_limits snapshots. Show used allowance start-to-end and percentage-point change separately for primary/secondary windows and window changes; tolerate one-second reset timestamp jitter. Unexplained decreases are separate uncertain segments. Missing observations remain unavailable; unchanged displayed percentage does not mean zero usage. These are account-level observations during the task, not exact project/agent charges or additive totals. Preserve project attribution and raw historical token records. Read append-only sessions incrementally for future updates.

Source: Nina, 2026-12-02, requested time and subscription allowance percentages in the HTML records instead of the existing display.
