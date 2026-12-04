# Logo Agent: single-launcher HTML workflow

Current decision from Nina, 2026-11-23: simplify handover for a nontechnical user. Provide one **Open Logo Tool** launcher that opens the existing HTML interface. Logo Agent runs scripts behind the scenes for requested adjustments. The user must not need terminal commands, MCP registration, browser extensions or manual connection setup. Any background service needed for same-page updates starts automatically. Agent Upgrade owns team configuration; Logo Agent owns implementation and testing. Status confirmed by Nina, 2026-11-24: the launcher is built. This document retains the build requirements as a reference for explicitly requested future feature work, not the default everyday request.

This decision supersedes the earlier custom-MCP-first plan from the same date. MCP is not required for this version and must not block the launcher or script workflow.

## Required user outcome

- Double-click **Open Logo Tool** to open the familiar HTML interface, with any needed local helper started automatically and without a visible console.
- Keep manual HTML controls usable. Logo Agent applies requested adjustments through scripts using the same layout and export logic. Show those changes in the launcher-opened HTML without requiring the user to reload or configure a connection.
- Package or provide an authorized tested setup for required runtime/dependencies; do not require the recipient to install developer tools or type commands. Do not claim portability on a clean computer unless tested; report remaining prerequisites plainly.
- Preserve original logos, current settings and unsaved work. Provide clear save/error messages, repeatable startup and simple recovery. Do not take over or reload a pre-existing file:/// tab without preserving its state.
- Verify the launcher, a script-driven adjustment visible in the HTML, a manual adjustment read back by the script, a durable save/reopen, and a correctly sized SVG using isolated samples. Include brief nontechnical usage instructions. Nina owns visual review.

Logo Agent chooses and tests the minimal implementation and packaging details within its application-maintenance scope. Keep implementation details out of the normal user workflow. The earlier technical considerations below remain applicable only where needed; they do not reinstate the superseded MCP requirement.

## Application and preservation

Use the latest `C:/Users/YOUR-NAME/Desktop/agent-teams/Logo Agent/logo-layout-tool.html`, obeying applicable folder instructions. Preserve its familiar HTML interface and existing layout/export behavior. Inspect current dependencies before selecting implementation libraries. Back up affected application files under the application's `_backup/` directory. Back up client settings with their owning project before migration. Preserve originals, distinct versions and intervening edits. Do not infer a client from `test-logos`, `template.png`, prior browser state or archived records. No workbook or checklist-binding writes.

## Required architecture

- A loopback-only local service serves the existing HTML at a documented local HTTP address. Provide a simple repeatable launcher, readiness check and clear shutdown behavior; prevent duplicate competing service instances.
- The HTML controls and agent calls use the same settings model, layout logic and export functions. Do not create a separate approximate renderer that can disagree with the visible page. An internal headless renderer is acceptable where DOM/canvas requires it; no desktop clicking or browser-extension connection is required.
- Add state synchronization so agent changes update the service-backed HTML without reloading the page, and manual HTML changes are visible to agent queries. Track project identity and state revision, serialize updates and reject stale writes instead of silently overwriting them. Show save/connection failures clearly and preserve pending edits during disconnection.
- Provide a tested script interface to the application functions. The HTML must remain usable without an active agent conversation. MCP is deferred; do not add it unless Nina requests it separately.

## Minimum operations

Expose clearly typed operations to inspect current project/state, load an explicitly authorized logo folder, list original logos and identifiers, set page dimensions/aspect ratio, update logo scale/position/visibility, change category order/headings, save settings, and export SVG. Validate inputs and return machine-readable changed values, revision, warnings and exact saved/exported paths. Reject ambiguous logo identity; never relabel a source logo by assumption. Only add other export formats when separately requested.

## File access and local request controls

Keep the service on loopback, validate Host and Origin, authenticate mutating HTTP requests, and authorize service event/subscription access. Restrict file operations to explicit application/project/output roots, checking canonical paths and traversal/symlink escapes. Serve only intended application assets; never expose arbitrary folders, request attachments or secrets as a public static tree. Do not log bearer tokens. Keep clients isolated. Preserve the current `logo-layout.json` format or provide a reversible tested migration. Use atomic saves and back up overwritten settings.

## Existing-tab migration

An already-open `file:///` page will not automatically become the new synchronized HTTP page. Never close, reload or navigate that tab or reset its storage. If its unsaved state cannot be read through an authorized supported connection, explain the one-time need to save/export current settings before opening the new local address. Build and test independently with sample inputs while that step is pending. Do not claim an unrelated background render updated Nina's visible tab.

## Acceptance and handoff

Use isolated sample projects. Verify launcher startup/readiness, script state read-back, manual-control-to-script updates, script-to-HTML updates without reload, conflict handling, durable save/reopen and an SVG with requested dimensions. Where a local service is used, test its root restrictions and unintended cross-origin mutations. Check HTML/JavaScript syntax and relevant existing behavior. Nina owns visual review; do not run an unsolicited visual-QC pass.

Save actual application code, tests and launcher beside the named application. Document the double-click workflow, backups, tested operations, limitations and recovery. Keep script instructions for the agent separate from recipient instructions. Logo Agent must not modify team profiles/dashboard/configuration. No MCP registration is required. Do not report this brief or a dependency/import check as a finished feature.


## Future feature work: retained build-prompt note

Use only when Nina requests feature development; do not pre-fill everyday dashboard requests with this prompt.

> Build the approved simple Logo Layout Tool workflow in .codex/logo-agent-service-spec.md. Provide one Open Logo Tool launcher for a nontechnical user, with scripts behind the existing HTML and automatic startup of any needed helper. Preserve the familiar manual controls and reuse existing layout/export logic. No user terminal commands, MCP registration, browser extension or desktop clicking. Preserve originals, back up affected files, and test actual script-to-HTML updates, manual-edit read-back, saving/reopening and SVG export with isolated samples. Implement and test the actual application, not just a plan; report the launcher path and remaining prerequisites.
