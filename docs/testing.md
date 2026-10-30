# Threadline test guide

## Run the automated acceptance suite

From the repository root:

```powershell
python -m unittest discover -s backend/tests -v
```

The suite creates an isolated temporary SQLite database for each test. It does not read, reset, or write the active `data/demo-run` database. It disables the background worker and stubs out MCP transport discovery so tests cannot make external calls.

## Coverage

`backend/tests/test_personal_ai_acceptance.py` sends natural-language chat prompts through the same chat handler used by the app, as well as exercising API-backed behavior:

- Health checks, duplicate source imports, local skill extraction, source-linked loop evidence, and source-deletion propagation.
- Chat question vs. capture intent, schedule lookup, exact-title deletion, persistent sessions, export, and request-ID replay without duplicate actions.
- WhatsApp, Google Calendar, and game requests with no configured provider; the assistant must report the missing connector and create no loop or egress receipt.
- Editable local skills, observe-only action rejection, per-action policy changes, approval, local reminders, undo, and global autonomy pause.
- Local `.ics` export and unsent email drafts.
- Workflow templates, simulation, execution of a read-only workflow, idempotent run retry, write-approval gate, and rejection of unknown tools.
- MCP raw-credential rejection, disconnected example connectors, and refusal to call an unavailable tool.
- Guided demonstration trace recording, credential masking, and stop/review lifecycle.
- Local scam triage, trusted-contact phrase verification, and private workspace export.
- Public demo upload and workflow-compilation restrictions.

## Conversation prompt checks

| Prompt sent to Threadline | Verified behavior |
|---|---|
| `when do i need to go on walk` | Reads memory; says no saved walk/date exists; creates no loop. |
| `when will i go??` | Uses the prior chat context; still reports no saved plan; creates no loop. |
| `Remember my walk every Friday` | Saves one recurring local commitment with its next date. |
| Repeat the same request ID | Replays the prior answer; does not duplicate the commitment. |
| `Delete my walk` | Removes the exact matching memory item. |
| `add 15th of everymonth i go cricket` | Saves a monthly recurrence on day 15 despite the missing space in “everymonth.” |
| `when do i go cricket?` then `delete the go` | Answers with the saved date, then deletes the matching “Go cricket” item. |
| `Send a WhatsApp message to my brother` | Says there is no verified messaging connector; sends nothing. |
| `Add this to Google Calendar` | Says there is no verified calendar connector; creates no remote event. |
| `Play chess for me` | Says there is no verified game/desktop connector; performs no action. |
| `Create a workflow named weekly prep to review my tasks` without a model key | Says Token Factory is not configured; does not claim a workflow was compiled or send egress. |
| Same request with Token Factory configured | Creates a reviewable one-message workflow preview; sends no model request until the user confirms. |
| `i will go on walk every 9th oof month` | Does not save before confirmation. |
| `yes save it` after Threadline invited saving | Saves “Go on walk,” monthly on day 9, with the original sentence as evidence. |
| `yes` or `yes do it` after the save invitation | Saves the preceding walk statement with its day-10 recurrence. |
| `do it` after the save invitation | Saves the preceding walk statement with its day-11 recurrence. |
| `save it` again | Confirms it is already saved; creates no duplicate and never creates a loop titled “It.” |
| `save it` without a prior item | Asks what to save; creates no loop. |
| `When is my next walk?` | Finds the saved monthly walk and answers with the stored next date. |
| `delete it` with an open loop titled “It” | Refuses the ambiguous pronoun and deletes nothing. |
| `delete 'It'` | Deletes only the exactly quoted title. |
| Open the connector tray with no configured server | Shows 0 verified external MCP servers and lists built-in local tools separately. |
| Save a monthly walk on day 15, ask when it happens, then say `change 15 to 20` | Updates the same loop to monthly day 20, recalculates the next date, retains evidence, and creates no duplicate. |
| Follow with `change it to every 22nd` | Edits that same loop using conversation context; it does not create a second loop. |
| Two monthly commitments match `change 15 to 20` | Asks which item to change and leaves both records untouched. |
| Open Live Assistant tools | Lists registered local tools and only MCP tools from enabled, handshaken servers; every run requires an approval checkbox and the API enforces confirmation for writes and external calls. |
| Open Agent Lab menu and choose `Capture a new skill` | Navigates directly to the Apprenticeship capture screen; workflow, connector, device, autonomy, preference, synthesizer, world model, and audit modules are also listed. |
| Run `memory.open_loops` from tool runner | Returns a local tool receipt; running `skill.scan_local` without backend confirmation returns HTTP 428. |

## What this does not prove

Passing local tests does not prove a third-party account is connected or that its external actions work. The test suite deliberately makes **no live** Token Factory request, MCP network call, WhatsApp message, provider-calendar write, game action, OpenShell policy check, or device-wide behavior capture. Those require separately configured services and an integration test on their real runtime. The current real product capability for unsupported providers is to fail closed and explain that no action was performed.

The running Vite app shell and its `/api/health` proxy receive HTTP 200. The automated suite is API-level; it is not a full browser automation or accessibility certification.

## Current run

Iteration 27 ran all 18 isolated acceptance test methods and rebuilt the frontend. Iteration 26 ran the earlier 16 acceptance methods; Iteration 23 also ran the 20-case workflow benchmark and 8-case adversarial workflow suite. See [the iteration reports](iterations/) for results and verification boundaries.
