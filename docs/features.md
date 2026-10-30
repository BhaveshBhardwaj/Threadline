# Threadline feature guide

This guide distinguishes working app behavior from optional integrations. A connector is available only after a real MCP handshake; a model is available only when Token Factory credentials are configured.

## Capture and persistent memory

- Import pasted text, `.txt`, `.md`, `.csv`, `.log`, `.eml`, and `.ics` files. Optionally watch the local `data/imports/` directory while the process runs.
- Parse candidate commitments from selected sources using local heuristics or an explicitly previewed and confirmed Nemotron request.
- Store sources, loops, evidence references, skills, decisions, approvals, workflow runs, and egress receipts in SQLite on the configured host.
- Capture a direct chat request such as “add 15th of every month I go cricket.” This creates an open appointment with the next date and an RRULE-style recurrence value. Repeated requests deduplicate; an optional request ID makes client retries idempotent.
- Search, inspect, correct, dismiss, or complete loops. Export workspace records as JSON. Deleting sources removes supported derived records according to the current schema.

## Chat memory and recovery

- Chat distinguishes questions from capture commands: asking when an event is scheduled only searches saved loops and reports when no date is recorded.
- Explicit exact-title requests such as “delete the Go” can remove matching open loops. Ambiguous titles are not silently deleted.
- Conversations are stored in the same local SQLite database. Reopen recent sessions from chat history, or start a new session without discarding older ones. Request IDs prevent a retried chat turn from applying the same change twice.
- Chat-side loop changes refresh the main workspace immediately. These questions and local memory actions do not call Token Factory.
- The application only began persisting chat at schema v17; conversations from before that upgrade were not saved and cannot be restored.

The database is not encrypted by the application. Deletion propagation does not cover every prototype table. Keep backups and use device encryption for sensitive data.

## Skills and workflows

Threadline includes editable Commitment scan, Daily reset, and Follow-up draft skills. A user can describe a workflow in one chat message. Threadline prepares a preview, and after the user confirms model egress, asks Nemotron to compile a typed plan from the registered tool catalog. Valid plans are stored as versioned workflow definitions. The user can inspect and simulate a run, then separately approve side effects.

The workflow runner supports registered local tools and currently connected MCP tools. It validates the graph and arguments, persists run/node receipts, supports resume, and uses an idempotency key for repeated run creation. These protections do not guarantee exactly-once behavior if an external service performed a side effect before the process failed to save its checkpoint. External actions require per-call approval; they do not inherit the local autonomy dial.

If Token Factory is not configured or the planner request is not confirmed, chat can still capture local commitments. No workflow is compiled by silently sending task text to a model.

## Local actions and autonomy

Threadline can create local reminders, store unsent drafts, and export `.ics` calendar files. It does not send email, add events to an authenticated provider calendar, or make payments. Local autonomy levels, pause controls, daily caps, approval queue, and eligible undo apply to Threadline's own registered local actions. Only the user changes autonomy levels.

## MCP integrations

Connector Studio supports actual MCP stdio, Streamable HTTP, and legacy SSE transports using the official Python SDK. Registration performs a protocol handshake and discovers tool schemas. Seeded connector records are disconnected examples until configured and verified. No Google, WhatsApp, Slack, game, or other account is bundled.

Remote calls require explicit approval after the user reviews the tool and arguments, whether the tool is annotated read-only or write-capable. The egress ledger stores the exact tool and argument payload sent to the server. Credentials are referenced by environment-variable name, not stored in connector configuration. Remote HTTP requires HTTPS; stdio commands require an explicit allowlist and confined workspace directory.

A protocol handshake is not an OAuth authorization grant or a security certification of the server. Configure only MCP servers you trust.

## Chat and voice

The Live Assistant accepts text and browser speech recognition/synthesis when the browser supports those APIs. Local heuristics handle selected capture and review actions. The Hermes-compatible adapter parses a narrow tool-call format; it is not the upstream Hermes Agent runtime. Local memory reads are implemented. External MCP calls surface a consent prompt before execution. General model planning is not yet a reliable arbitrary-task executor.

## Demonstration learning prototype

The Apprenticeship screen can record a guided demonstration trace from events submitted by the app UI and produce an inspectable workflow draft. The active-window endpoint can read limited foreground-window metadata on supported Windows environments. This is not a continuous capture service, does not observe arbitrary input across applications, and cannot robustly replay arbitrary GUI tasks. Sensitive text masking is heuristic; do not record credentials or personal data.

## Other local prototypes

The Sovereign Hub contains preference scores, conformal-style gates, synthesized-tool drafts, causal-trial calculations, horizon forecasts, dream reports, a local hash-chain view, backtests, and chaos probes. These are exploratory local prototypes. They do not establish formal safety guarantees, independent verification, OpenShell attestations, always-on cloud operation, or AGI.

## Privacy and models

Before a confirmed model call, the UI exposes a minimized request and applies pattern-based redaction. Redaction can miss names, addresses, and context. The exact confirmed request and result status are recorded locally. No model request occurs in local-only mode. After a user approves an MCP call, its exact arguments are sent to that server and logged. Local data remains on the configured host except for the specific payload the user approves for egress.

NVIDIA Nemotron 3.5 Lightning and Nemotron 3 Super are configured for optional inference through Nebius Token Factory. Model IDs and availability can change. Hermes Agent, NemoClaw orchestration, and Nebius Serverless scheduling are not part of the running app process.

See [the SRS](SRS.md), [workflow runtime](agent-os/workflow-runtime.md), [standards assessment](agent-evaluation.md), and [iteration notes](iterations/).

## Installable app (PWA)

Threadline can be installed from a supported browser on desktop or phone using **Install app** or the browser's **Add to Home Screen** action. The installed app uses the same React interface and FastAPI endpoints as the website. It is a progressive web app, not a separately packaged native Android/iOS application.

Serve it from HTTPS for installation on other devices; `localhost` is accepted for local development. The FastAPI backend must be running and reachable from the device for memory, imports, workflows, model previews, and connectors. The service worker caches only the app shell and static assets. It deliberately bypasses `/api/`, so there is no offline access to local memory and API records are not cached by the browser worker.
