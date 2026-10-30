# Iteration 22: Chat intent, persistent conversations, and memory synchronization

**Date:** 2026-10-30
**Status:** Implemented; local build and API checks passed.

## Problem

Chat treated a question about when to go for a walk as a request to save a commitment. It created duplicate `Go` loops, then answered without reliable schedule evidence. Users also could not delete the mistaken items from chat, and conversations were lost when the chat closed or reloaded. The main workspace could remain stale after a chat-side memory change.

## Changes

- Added SQLite schema v17 tables for chat sessions and ordered user/assistant turns, with request-ID idempotency.
- Added session create/list/load endpoints. The UI restores the most recent session, can reopen prior sessions, and starts a separate session on request.
- Made capture intent explicit. Schedule questions and memory lookups are read-only and do not create loops.
- Added schedule lookup grounded in open-loop titles, details, and evidence. Missing dates are reported as missing; the assistant does not infer a free time or claim a calendar was checked.
- Added exact-title deletion in chat, including removal of duplicate rows with the same title. Ambiguous or broad deletion requests are not silently applied.
- Refreshes the workspace immediately after chat creates or deletes memory.
- Included chat sessions and turns in local workspace export.
- Chat and memory lookup remain local; this repair generated no model egress.

## Acceptance results

| Check | Result |
|---|---|
| Ask “when do I need to go on walk?” | Read-only schedule lookup; zero loops created. |
| Ask when after a walk question with no saved date | Reports no recorded date/time; does not guess. |
| Create a commitment explicitly | One loop created; repeating the same request ID does not duplicate it. |
| Delete an exact title with duplicate rows | Both matching `Go` rows removed; unrelated rows are not targeted. |
| Retry a chat turn with the same request ID | Existing result replayed without a duplicate turn or action. |
| Load a saved conversation | Session and ordered turns returned from SQLite. |
| Active demo workspace repair | The two unintended `Go` rows were deleted from the existing `data/demo-run` database. It now has zero open loops. |
| Production frontend build | `npm run build` passed. |
| Python syntax and whitespace checks | `python -m compileall -q backend/app` and `git diff --check` passed. |

## Decisions and limits

- Questions about a schedule never create commitments. Users must use an explicit save/add/remind command to capture one.
- The local chat intent layer is deterministic and narrow; it is not general task understanding and does not make account actions.
- Existing chat turns from before schema v17 were never stored, so the user's earlier conversation cannot be reconstructed. Sessions persist going forward.
- Schedule lookup only knows Threadline memory; there is no connected calendar unless the user configures and verifies a suitable MCP connector.
- The active demo database stays in place and uses synthetic/demo workspace state. No remote inference was used for the repair.

## Files and records

Backend: `backend/app/live_chat.py`, `backend/app/db.py`, `backend/app/api.py`.
Frontend: `frontend/src/components/LiveAssistant.jsx`, `frontend/src/components/LiveAssistant.css`, `frontend/src/App.jsx`.
Requirements and feature summary: `docs/SRS.md`, `docs/features.md`.
