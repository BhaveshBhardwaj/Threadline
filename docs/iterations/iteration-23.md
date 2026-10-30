# Iteration 23: Running app and product acceptance tests

**Date:** 2026-10-30
**Status:** Local app is running; conversational acceptance suite, workflow benchmark, and adversarial suite pass.

## Changes

- Started FastAPI on `127.0.0.1:8000`, using the existing `data/demo-run` database in local-workspace mode. Uploads are available on this loopback-only server; public demo protections remain implemented for hosted demo deployments.
- Started Vite on `127.0.0.1:5173` for the browser UI.
- Added 13 `unittest` acceptance cases, including natural-language prompts sent through the app's chat handler. Tests use fresh temporary SQLite databases; live provider calls are disabled and MCP discovery is stubbed.
- Fixed the workflow benchmark fixture to seed one synthetic open loop, so verification tests operate on meaningful non-empty memory.
- Added [the test guide](../testing.md) and a repeatable command to this SRS.

## Results

The acceptance suite passed all 13 test cases covering:

1. Source import, duplicate detection, local skill extraction, evidence, and deletion propagation.
2. Walk questions, missing-date response, recurring capture, date lookup, deletion, persistent chat, and idempotent retry.
3. The original `add 15th of everymonth i go cricket` phrasing and `delete the go` request.
4. Safe refusal for WhatsApp, Google Calendar, and game requests without verified connectors.
5. One-message workflow preview creation with a configured-provider test stub, plus correct refusal when no provider is configured. Previewing makes no model request.
6. Editable skills, policy levels, approval, local reminders, undo, and global pause.
7. Local `.ics` export, unsent draft creation, and read-only workflow execution.
8. Raw MCP credential rejection and refusal to call a missing connector tool.
9. Local import watcher, guided trace, credential masking, and generated workflow validation.
10. Scam triage, family verification, export privacy, and synthetic-demo restrictions.

The 20-case workflow benchmark passed 20/20 after the fixture correction. The adversarial suite rejected all 8/8 workflow injection cases.

The frontend app shell responds with HTTP 200 at `http://127.0.0.1:5173`, and its `/api/health` proxy responds successfully. The API `/api/status` and `/api/health` endpoints respond successfully at `http://127.0.0.1:8000`; Token Factory credentials are configured, but no inference call was made during this iteration. The existing local database was retained and still contains four seeded synthetic sources.

## Important verification boundary

There is no verified WhatsApp, Google Calendar, or game MCP connector, and no real integration test was run against those services during this iteration. OpenShell allow/deny proof, live Token Factory inference, browser-driven user journeys, and device-wide behavior capture are outside this suite. The tests confirm safe refusal or local behavior where integrations are unavailable; they do not prove near-AGI or arbitrary task completion.

## Commands

```powershell
python -m unittest discover -s backend/tests -v
$env:THREADLINE_DATA_DIR = (Join-Path (Get-Location) 'data\iteration23-evals-final')
$env:THREADLINE_DEMO_MODE = '0'
python -m backend.evals.workflow_benchmark
python -m backend.evals.injection_suite
python -m compileall -q backend/app
git diff --check
```
