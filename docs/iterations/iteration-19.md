# Iteration 19 — Safe Live Assistant tool-call bridge and local run

**Date:** 2026-10-30
**SRS:** 1.7

## Changes

- Added a Hermes-compatible XML/JSON tool-call parser to the Live Assistant integration. This is not the upstream Hermes Agent runtime.
- Restricted model-directed tool calls to three local read-only operations: list open loops, list source metadata, and read a short preview by source ID. Device, filesystem, synthesized-code, connector, and write calls fail closed.
- Added tool schemas and instructions to the Nemotron conversational request. Tool-call thoughts are not returned to the user.
- Corrected README and feature-guide language: connector rows are seeded records with canned external-app results, the local dream report is not a Nebius Serverless job, and the privacy chain is not an OpenShell attestation.

## Local run evidence

- Started the production UI/API build at `http://127.0.0.1:8000` in synthetic demo mode using `data/demo-run`; upload routes and the import watcher are disabled.
- `/api/status` returned `ok=true`; `/api/health` returned `demo_mode=true`, four synthetic sources, and no real source data. The UI returned HTTP 200.
- The API reported 24 catalog entries and six seeded connector rows. These are not live OAuth/MCP integrations.
- Python module compilation and the frontend production build succeeded after the change.
- Confirmed the parser accepts a valid `memory.open_loops` call and the executor rejects device and filesystem tool names. No Token Factory request or external tool execution was made.

## Acceptance and limits

- The app runs locally and the Hermes-compatible adapter can parse the expected call format and dispatch only its read-only allowlist.
- A `hermes_agent` Python package or Hermes CLI is not installed. Nemotron tool-call behavior was not checked with a live inference request, so full end-to-end operation is unverified.
- The six connector records return fixtures in this build. Dream reports, privacy attestations, autonomy statistics, and chaos probes remain prototypes without the guarantees claimed by some earlier copy.
- This iteration does not establish hosted availability, public repository access, or a Nebius Serverless deployment.
