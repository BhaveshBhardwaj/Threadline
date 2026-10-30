# Threadline Software Requirements Specification

**Version:** 2.3 | **Status:** Adds short contextual confirmations and accurate MCP/local-tool status in the interface. | **Updated:** 2026-10-30

## 1. Purpose and scope

Threadline keeps commitments from user-selected notes, email files, and calendar files in a persistent local workspace. Chat can directly save a commitment, and a single message can request creation of a workflow preview. Users approve model egress and separately approve workflow side effects. A real MCP client can connect to user-configured servers. Threadline is not a general-purpose autonomous computer-use agent or AGI; account integrations require the user to supply and verify a compatible MCP server.

## 2. Functional requirements

| ID | Requirement | Acceptance condition |
|---|---|---|
| FR-01 | Import pasted text and `.eml`, `.ics`, `.txt`, `.md`, `.csv`, `.log` files. | Sources are parsed locally and duplicate content is detected. |
| FR-02 | Extract tasks, promises, waiting items, and dates locally or through Nemotron. | Candidate loops include confidence and source references. |
| FR-03 | Show inspectable source evidence. | Model quotes are validated against the source before display. |
| FR-04 | Correct or dismiss memory, and delete a source. | Deleting a source removes directly derived loops. |
| FR-05 | Provide reusable editable skills. | User can edit and run a selected skill over imported sources. |
| FR-06 | Provide local reminder, draft, and calendar-export tools. | Each action is recorded; email is never sent. Calendar export always asks for approval. |
| FR-07 | Assign an autonomy level L0-L4 per action type and life area. | User changes are persisted; L0 rejects actions and L1 queues them. |
| FR-08 | Provide private shadow mode and statistical promotion evidence. | Predictions abstain until five prior decisions; later choices score agreements; API exposes the 95% Wilson lower bound and never raises autonomy automatically. Promotion requires at least 40 scored predictions and a lower bound of at least 0.80. |
| FR-09 | Enforce a global pause, per-action daily caps, and action reversibility. | Pause/cap prevent automatic execution; only local reminders and drafts may auto-run; calendar exports cannot be promoted above L1. |
| FR-10 | Support a ten-minute undo ledger and demotion. | Undo deletes a local reminder or deactivates a local draft, records an inverse receipt, and lowers that action type by one level. |
| FR-11 | Preview model egress and keep an exact receipt. | Remote scans require a single-use, ten-minute preview bound to selected source digests, skill text, model, and request body. |
| FR-12 | Keep data local by default; export and delete. | JSON export includes source memory, policies, autonomy setting, actions/undo receipts, reminders, activity, scam-check receipts, non-secret family profile metadata, precommitments, workflow runs/checkpoints, and egress ledger; no model call occurs without explicit confirmation. |
| FR-13 | Run a local import watcher and daily review. | Worker records local activity; it never sends content to a model. |
| FR-14 | Triage suspicious message text locally. | Explainable pressure signals and safety steps are returned; only a digest, length, and signal labels are stored, with zero model egress. |
| FR-15 | Verify a trusted contact with a private phrase. | Phrase is PBKDF2 salted-hashed and never returned by profile APIs; verified and failed checks are logged locally. It is static in this iteration, so it must be shared through a trusted channel and is not a rotating challenge. |
| FR-16 | Compile a supported plain-language quiet-hours precommitment. | Red-team boundary checks pass; the API checks active rules when proposing and approving actions, blocks automatic execution, and requires/logs a typed reason to override manually. |
| FR-17 | Keep hosted demo synthetic-only and prevent public API-key abuse. | With `THREADLINE_DEMO_MODE=1`, pasted/file imports and custom model workflow compilation return 403, the folder watcher is disabled, and only curated demo samples can be loaded. |
| FR-18 | Show aggregate model data movement. | The privacy panel reports file attachments, request attempts, successful responses, regex redaction matches, local scans, and request payload characters; local-only scans produce no egress request. |
| FR-19 | Replay earned autonomy over a synthetic week. | A seven-day replay uses the live Wilson/majority helper functions, presents the threshold evidence and an unearned approval-only example, and writes no workspace records. |
| FR-20 | Measure local extraction on a labeled synthetic corpus. | A repeatable 60-source command reports source-level precision, recall, and F1 for local heuristics and offers an opt-in, explicitly confirmed Nebius comparison on synthetic data. |
| FR-21 | Render the source import guide without runtime errors. | The Sources view resolves all file-format icons and renders with both empty and populated source lists. |
| FR-22 | Enforce runtime network allowlists outside the model. | OpenShell accepts the Threadline sandbox policy, permits the listed endpoint in a synthetic verification sandbox, and blocks an unlisted endpoint with a policy-denial log. |
| FR-23 | Start the app container under the Threadline sandbox filesystem policy. | The container working directory is writable Threadline data, app code remains in `/app`, and Uvicorn starts with `/app` as its explicit import root. |
| FR-24 | Call Nebius through an OpenShell-managed credential. | The real API key remains in provider storage, the app sees only a placeholder, Threadline preview-confirm-scan succeeds on synthetic sources, and the egress receipt records the model and minimized body. |
| WF-01 | Represent workflows as typed, versioned DAG data. | Schema rejects unknown fields/node types, duplicate IDs, invalid references, missing dependencies, and cycles. |
| WF-02 | Restrict workflow execution to registered tools and enforce declared permissions. | Unknown tools fail validation and cannot be dispatched; current tools have local-only egress, and reminder/draft proposals pass through the existing L0-L4 action policy, pause, caps, precommitments, review queue, and undo. |
| WF-03 | Simulate workflow effects before execution and require approval for local writes. | Simulation makes no tool calls; a write workflow without `approved=true` is rejected. |
| ENG-01 | Persist workflow and node checkpoints for recovery. | Completed nodes are stored in SQLite and resume skips their checkpoints; run IDs and optional idempotency keys are stable. |
| SEC-01 | Reject model egress and arbitrary code in the initial executor. | Nonzero token, spend, or egress budgets fail static validation; no `model`, `code`, or `web` node can pass schema validation. |
| MEM-01 | Propagate source deletion to workflow-derived memory. | Deleting a source deletes workflow receipts and checkpoint outputs linked to that source. |
| WF-04 | Compile a distinct, versioned workflow from a user request or skill revision. | User can inspect a redacted Token Factory request, confirm compilation, and receive a schema-validated workflow composed only of registered tools. |
| WF-05 | Keep workflow plans editable and inspectable before every run. | A saved plan has a versioned spec, dry-run lists each tool and side effect, and local writes require explicit approval at execution. |
| WF-06 | Check value types, dependencies, and declared taint between workflow nodes. | Every node reference names a declared upstream output and dependency; incompatible types or understated untrusted taint fail validation. |
| SEC-02 | Keep compiler egress explicit and minimized. | No source or memory content is included in the planner request; the exact outgoing JSON is previewed and its confirmed request is stored in the egress ledger. |
| WF-07 | Support dynamic control flow with map, branch, and bounded loop nodes. | Map fans out over list outputs; branch evaluates conditions deterministically without `eval()`; loops are bounded up to 10 iterations. |
| FR-25 | Capture direct commitments from chat in persistent memory. | “Add 15th of every month I go cricket” creates one monthly appointment with next due date and recurrence metadata; replay with the same request ID creates no duplicate. |
| FR-26 | Create a user-requested workflow from one chat message. | Chat creates a visible compile preview without model egress; only explicit confirmation sends the minimized task and tool manifest to Token Factory. |
| FR-27 | Prevent false action success for missing integrations. | WhatsApp, calendar-provider, game, and desktop-control requests return an unavailable message unless a relevant MCP tool has completed a real handshake; no canned success is returned. |
| FR-28 | Connect user-configured MCP servers through standard transports. | Streamable HTTP, legacy SSE, and allowlisted stdio perform initialize/list-tools handshake; only successful connectors enter active catalog. |
| SEC-03 | Obtain per-call user approval for all external MCP tool calls. | Unconfirmed read or write calls return HTTP 428; UI displays server/tool/arguments, and confirmation is required before invocation. |
| SEC-04 | Keep MCP credentials out of persisted connector config. | Raw credential values fail validation before DB persistence; config may refer only to environment variable names. |
| FR-29 | Record exact MCP egress arguments. | A confirmed call creates an egress-ledger receipt with destination, tool name, and exact argument JSON. |
| FR-30 | Keep demonstration capture claims aligned with actual observability. | App labels the current trace feature a guided recorder; no claim of continuous cross-app capture or reliable arbitrary GUI replay is made. |
| SEC-05 | Prevent unreviewed conversational model egress. | Ordinary chat does not send message text, history, or workspace memory to Token Factory; model access occurs only through explicit scan or workflow preview/confirmation routes. |
| APP-01 | Provide an installable app with the same workspace features. | A supported browser can install the PWA from HTTPS/localhost; manifest, icons, app shell, and install affordance are present; it uses the existing API and does not cache `/api/` responses. |
| CHAT-01 | Persist chat sessions and turns across modal close, reload, and app restart. | Session/message records are stored in SQLite, the recent conversation list opens saved sessions, and retries with a request ID do not duplicate turns. |
| CHAT-02 | Separate memory questions from memory writes. | Questions such as “when do I need to go for a walk?” only query existing loops and never create a loop; missing dates are reported as missing, never guessed. |
| CHAT-03 | Delete a mistaken loop by explicit title from chat. | “Delete the Go” permanently removes exact-title open loop rows; ambiguous partial matches are rejected without deletion. |
| CHAT-04 | Synchronize chat mutations with the visible workspace. | A loop create/delete response triggers an immediate workspace refresh; the API remains the source of truth. |
| CHAT-05 | Resolve short save confirmations from the conversation without inventing a title. | “Yes, save it” after an assistant save invitation saves the preceding statement with its original evidence; “save it” after a successful save does not duplicate it; without a clear referent it asks what to save. “Every 9th oof month” is interpreted as a monthly day-9 recurrence. A quoted title such as “It” can be deleted exactly, while unquoted ambiguous pronouns are rejected. |
| MCP-UI-01 | Distinguish verified external MCP servers, disconnected examples, and built-in local tools. | UI counts only enabled servers with a successful MCP handshake as connected; it reports local tools separately and labels seeded integration cards as examples, not live connectors. |
| TEST-01 | Keep a repeatable acceptance suite for implemented local features and safety limits. | Isolated API tests cover import/extraction, memory provenance and deletion, chat intent/history/idempotency, local skills, policies/actions/undo, calendar export, workflow validation/simulation/approval, MCP credential and confirmation boundaries, guided traces, scam triage, family verification, export, and synthetic-demo restrictions. No test sends external egress. |
| WF-08 | Provide independent verification nodes and quality check tools. | Workflow verifier checks completeness and outputs; `verify.check_output` inspects structure and evidence provenance. |
| ENG-02 | Enforce saga-style reverse compensation and rollback. | Failed multi-step workflows reverse completed side effects using tool inverses (`remove_derived_loops`, `delete_local_draft`, `undo_action`). |
| ENG-03 | Provide bounded self-repair loops for failing nodes. | Failed nodes auto-repair and retry up to 2 attempts with durable audit logging in `workflow_repair_logs`. |
| TRG-01 | Support scheduled cron and reactive event workflow triggers. | Worker 20s poll loop fires active schedules and triggers workflows on new source imports. |
| SK-01 | Manage skill lifecycle and regression test case snapshots. | Wilson 95% bound determines promotion eligibility; promoting snapshots verified inputs/outputs to `workflow_test_cases`. |
| EVAL-01 | Verify system reliability with repeatable benchmarks and injection suites. | Automated 20-task benchmark and 8-attack injection security suite achieve 100% pass and block rates. |
| AG-01 | Restrict model-directed Live Assistant tool execution. | The model adapter may read local memory/source data or propose a connected read-only MCP call; the external call is not dispatched until its server, tool, and arguments are explicitly approved. Device controls and synthesized code are not dispatched from model output. |

Iteration evidence is maintained in [`docs/iterations/`](iterations/), with OpenShell runtime logs and health-check results in [`docs/evidence/`](evidence/).

## 3. Autonomy state and limits

- **L0 Observe:** extraction/search only; action proposals are rejected.
- **L1 Ask:** actions wait in the review queue.
- **L2 Undo window:** opted-in reversible local reminder/draft actions may run automatically and can be undone for ten minutes.
- **L3 Daily report:** same bounded local execution as L2, with an additional activity report entry.
- **L4 Capped:** same local tool allowlist, checked per-action daily cap, global pause, and undo.

Shadow mode uses an interpretable majority-choice baseline, not an LLM claim about user intent. It abstains until five prior explicit choices exist. Scored prediction data is not shown on pending actions. Current policy controls are application/database enforcement; they are not a substitute for OpenShell or OS-level isolation. Manual user approvals remain possible while the global automation switch is paused.

## 4. Data model and interfaces

SQLite schema version 17 stores sources, loops, skills, policies, actions, reminders, egress events, scan previews, daily reviews, app settings, scam checks, family profiles, contracts, workflow runs/checkpoints/definitions/versions/previews, demonstration traces, and chat sessions/messages. Loop rows support recurrence metadata and chat request IDs; workflow runs persist whether their side effects were approved. Policies contain autonomy level, life area, shadow aggregates, and daily cap.

Main interfaces include `GET/PUT /api/policies/{action_type}`, `GET/PUT /api/autonomy`, `POST /api/actions/{id}/undo`, action proposal/decision routes, source/skill/loop routes, and the exact-preview scan routes.
Workflow interfaces include compiler preview/confirmation, template and manifest listing, static validation, simulation, version inspection, custom workflow deletion, durable run/resume, and run receipts under `/api/workflows/`. The compiler preview is verified; live compiler inference is pending.
Quiet-hours precommitments use `GET/POST/DELETE /api/contracts`; supported rule text is intentionally narrow, and time windows use the application host's local clock. The aggregate egress panel uses `GET /api/egress/summary`; the non-persistent simulation uses `POST /api/demo/simulated-week`.

## 5. Privacy and safety

- Pattern redaction may miss names, addresses, or sensitive context. The exact request preview remains the review boundary; do not promise anonymization.
- SQLite is not encrypted by the app. Use device-level encryption for personal data.
- Autonomy currently applies only to supported local reminders and unsent drafts. Calendar exports and every external MCP action require review. User-configured MCP support does not imply that any service account is connected.
- Application-level caps and permissions are enforced by FastAPI before local tool execution. OpenShell/NemoClaw still require a separate configured and tested runtime.
- The first precommitment compiler only understands a blocker phrase, an action scope, and one 24-hour time range. It is not a general natural-language policy engine. A human can override an active rule by entering a reason; this is an audit/friction feature, not a lock against coercion or a substitute for consent.
- Public demos must use synthetic data.

## 6. Iteration record

| Iteration | Focus | Status | Evidence / remaining work |
|---|---|---|---|
| 01 | Requirements, schema, import parsers, core API | Implemented | [Iteration 01](iterations/iteration-01.md) |
| 02 | UI, reusable skills, source memory, egress | Implemented | [Iteration 02](iterations/iteration-02.md) |
| 03 | Packaging and submission documentation | Local package complete; cloud/runtime pending | [Iteration 03](iterations/iteration-03.md) |
| 04 | Release readiness and model catalog verification | Model IDs checked against current Nebius catalog; live call/public deployment blocked by missing credentials and publishing setup | [Iteration 04](iterations/iteration-04.md) |
| 05 | Earned autonomy engine | Implemented and locally verified | [Iteration 05](iterations/iteration-05.md) |
| 06 | Local scam triage and contact phrase verification | Implemented and locally verified | [Iteration 06](iterations/iteration-06.md) |
| 07 | Ulysses quiet-hours precommitment compiler and API gate | Implemented and locally verified | [Iteration 07](iterations/iteration-07.md) |
| 08 | UI encoding cleanup and user-facing feature inventory | Implemented; production frontend build passed | [Iteration 08](iterations/iteration-08.md) |
| 09 | Live Token Factory/OpenShell proof and demo safety | Model IDs verified; demo ingestion gate implemented. Live inference awaits key; OpenShell install is in progress and policy proof is pending; repository is not publicly viewable yet | [Iteration 09](iterations/iteration-09.md) |
| 10 | Simulated-week evidence and extraction evaluation | Local simulation, privacy totals, and 60-source heuristic evaluation implemented; Nemotron metrics await key | [Iteration 10](iterations/iteration-10.md) |
| 11 | Sources-view render crash | Fixed missing icon import; frontend build passed | [Iteration 11](iterations/iteration-11.md) |
| 12 | OpenShell installation and policy proof | Local gateway and sandbox allow/deny verified; Threadline image starts under policy | [Iteration 12](iterations/iteration-12.md) |
| 13 | OpenShell-managed Nebius inference | Synthetic preview-confirm-scan succeeded through endpoint-bound provider; exact egress receipt captured | [Iteration 13](iterations/iteration-13.md) |
| 14 | Deterministic workflow runtime foundation | Typed spec, manifest registry, static validator, simulation, explicit local-write approval, source-linked deletion, and durable per-node checkpoints implemented and API-verified | [Iteration 14](iterations/iteration-14.md) |
| 15 | User-demand workflow compiler and Agent Workflows UI | Exact egress preview and compiler UI verified; no compile-confirm Token Factory call made in this iteration | [Iteration 15](iterations/iteration-15.md) |
| 19 | Hermes-compatible chat adapter | Read-only local tool parser added; not upstream Hermes Agent | [Iteration 19](iterations/iteration-19.md) |
| 20 | Chat memory, user-demand workflow, and MCP safety repair | Local recurrence/idempotency and workflow-preview API verified; frontend production build passes; true third-party accounts and model compilation remain unverified | [Iteration 20](iterations/iteration-20.md) |
| 21 | Installable app shell | PWA manifest, icons, service worker, and install affordance added; production build and static asset routes verified; offline API use is intentionally unsupported | [Iteration 21](iterations/iteration-21.md) |
| 22 | Chat/memory intent and synchronization repair | Tested against the active demo database: deleted two unintended “Go” rows; memory query created zero loops; follow-up reports missing date; session turns persist; no model egress | [Iteration 22](iterations/iteration-22.md) |
| 23 | App startup and prompt-level acceptance coverage | 13 isolated acceptance cases, 20/20 workflow benchmark, and 8/8 adversarial cases pass; local UI/API are running at `http://127.0.0.1:5173` and `http://127.0.0.1:8000`; external messaging/calendar/game integrations remain unconfigured | [Iteration 23](iterations/iteration-23.md) |
| 24 | Contextual save and monthly walk intent repair | Prompt tests reproduce the pasted conversation; contextual confirmation captures “Go on walk” monthly on day 9, preserves the original quote, prevents duplicate “It”, exact quoted-title deletion works, and “When is my next walk?” reads memory. An approved workflow compile request returned an invalid DAG and was not saved. | [Iteration 24](iterations/iteration-24.md) |
| 25 | Short affirmative turns and truthful MCP status | “Yes”, “yes do it”, and “do it” save only after an explicit assistant invitation; connector UI separates 9 local tools from 0 verified external MCP servers and marks 6 seeded cards as examples | [Iteration 25](iterations/iteration-25.md) |
| 26 | Conversational recurrence edits | A date-change follow-up such as “change 15 to 20” updates the uniquely matched open monthly loop, keeps its identity and evidence, recalculates the next occurrence, and refuses ambiguous matches | [Iteration 26](iterations/iteration-26.md) |
| 27 | Live Assistant tool and Agent Lab access; general safe loop edits | Assistant dropdown exposes all registered local tools and handshaken MCP tools with explicit run approval; Agent Lab modules are directly reachable; recurrence and date edits update an existing unique loop, while ambiguous edits ask for clarification | [Iteration 27](iterations/iteration-27.md) |

## 7. Known limits and next work

No OAuth integration is bundled. WhatsApp, calendar-provider, and game actions require a user-configured MCP server; no such account is currently claimed connected. Nebius Serverless scheduling, upstream Hermes Agent runtime, and NemoClaw orchestration are not part of the app process. Ordinary chat and memory operations run locally; explicit scan/workflow planning are the model egress paths. Chat history created before Iteration 22 was not stored by earlier versions and cannot be recovered. The chat adapter is Hermes-compatible, not the Hermes Agent runtime. Workflow compile previews have been verified without inference; generated-plan quality and live planner inference are unverified. Continuous passive behavior capture, general GUI replay, arbitrary code, and unrestricted autonomous task execution are out of scope. OpenShell verification is a separate deployment artifact, not an app-level sandbox. See [the standards assessment](agent-evaluation.md) for a frank capability and safety gap analysis. “Near AGI” is an aspiration, not an acceptance criterion or an evidenced capability.

The workflow compiler now proposes user-specific DAGs, but it is not AGI or fully autonomous. The installed tool set remains deliberately small, and the compiler call has not yet been exercised live. Formal taint propagation across arbitrary node outputs, general map/branch/loop control, async durable scheduling, independent verification, bounded repair, compensating transactions, and skill promotion tests/shadow-runs are not yet implemented. See [workflow runtime boundaries](agent-os/workflow-runtime.md).
