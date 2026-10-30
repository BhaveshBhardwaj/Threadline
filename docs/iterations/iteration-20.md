# Iteration 20 — Chat-to-memory, workflow demand, and connector truth

**Date:** 2026-10-30

## Goal

Repair the broken direct-chat capture shown by the user, make a single text request produce a workflow preview, stop claiming mock integrations succeeded, and establish explicit behavior for user-configured MCP tools.

## Changes

- Chat capture saves an open loop directly to SQLite. The tested “15th of everymonth I go cricket” variant creates an appointment titled “Go cricket”, due on the next 15th, with `FREQ=MONTHLY;BYMONTHDAY=15`; duplicate request IDs do not duplicate rows.
- A workflow/skill demand in chat creates a local compiler preview in the same response. No planner inference is sent until the user confirms the exact egress payload.
- Common WhatsApp, calendar-provider, and game/desktop requests no longer claim fake success. When a relevant handshaken MCP server is missing, chat explicitly reports that it did not act. When present, chat routes toward a compiled workflow and its separate approval.
- Replaced canned seeded connector successes with a persistent MCP client using the official Python SDK v1 for stdio, Streamable HTTP, and legacy SSE. Only a successful handshake and tool discovery marks a connector active.
- External MCP calls (including tools marked read-only) require explicit per-call confirmation because their arguments leave the host. Tool arguments are validated against the discovered schema, and confirmed requests create an exact egress receipt.
- Connector config rejects raw credential values before persistence; credentials can be referenced through environment variable names. Stdio commands require an allowlist and a workspace-confined working directory.
- UI now shows actual connection state, exposes config JSON, displays the external call confirmation control, and limits chat tool chips to verified read-only MCP tools.
- Replaced inflated README feature claims; added a standards/capability assessment; updated the feature guide and SRS.

## Acceptance and verification

- `python -m compileall -q backend/app`: passed.
- `npm run build`: passed.
- `git diff --check`: passed (only line-ending notices).
- Throwaway SQLite API run: direct recurrence chat returned `loop_created`; exact title/date/rule persisted; retry with the same request ID retained one row.
- Throwaway API run: workflow request returned `workflow_compile_preview` and a preview ID; the test did not confirm it and made no model call.
- A disposable local FastMCP stdio server completed the real MCP handshake, tool discovery, and tool call. Through the API, an unconfirmed call returned HTTP 428; the confirmed call succeeded and created an egress receipt containing the exact arguments.
- No third-party account/server or live Token Factory workflow compilation was used in verification.

## Standards and decisions

- “Near AGI” is not a normative standard or a measured Threadline capability. `docs/agent-evaluation.md` maps current evidence and gaps to NIST AI RMF/GenAI Profile, OWASP Top 10 for Agentic Applications 2026, and current MCP protocol revisions.
- Python MCP SDK v1 is intentionally retained for the current Python 3.10 local environment. It targets MCP protocol through 2025-11-25; MCP 2026-07-28 stateless discovery requires a later SDK/runtime migration. This is a known interoperability gap.
- Browser speech is user-triggered; demonstration traces are guided prototypes, not continuous passive capture. No arbitrary application replay is claimed.
- Real WhatsApp/calendar/game actions require the user to configure and authorize a compatible MCP server. No account is bundled or claimed connected.

## Known limits

- Live Nemotron workflow compilation and generated-plan quality are unverified here.
- No third-party MCP account/server is configured; seeded examples remain disconnected until users configure and probe them.
- The app database is not encrypted, redaction is heuristic, MCP remote servers are not audited, and external side effects cannot be guaranteed exactly once across process crashes.
- OpenShell evidence is separate from the in-app MCP execution process. Nebius Serverless and upstream Hermes Agent are not running as part of the app.
