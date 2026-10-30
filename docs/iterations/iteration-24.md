# Iteration 24: Contextual saves and workflow-compile failure handling

**Date:** 2026-10-30
**Status:** Contextual save behavior implemented and covered by prompt-level tests.

## Prompt failure reproduced

The pasted conversation showed three related intent failures: a statement about walking was not captured after “yes, save it”; a later “save it” was captured as a loop literally titled `It`; and “When is my next walk?” did not match the schedule-query parser. The same transcript also included an explicit approval to compile a workflow skill.

## Changes

- Short save confirmations now resolve only when the preceding assistant response explicitly invited saving. The previous user statement is stored as evidence for the resulting loop.
- Repeating “save it” after a successful save says it is already saved and does not create a duplicate.
- A context-free “save it” asks which item to save rather than creating an `It` record.
- Added monthly recurrence parsing for “every 9th of the month,” including the speech-to-text typo “every 9th oof month.” The extracted title is `Go on walk` and the original phrase remains the evidence quote.
- Added “When is my next walk?” as a memory schedule query.
- Added a prompt-level test that replays the reported dialog and verifies the complete save/lookup/repeat flow.

## Approved workflow request result

The unused workflow preview matching the pasted request was found and submitted to Token Factory after the user's explicit approval. The request used `nvidia/Nemotron-3_5-Lightning` and produced egress receipt `2bf4a580-84be-4d1d-8727-8abd6060b7fa`. Token Factory returned a candidate with invalid DAG references (`sources`, `$source_id`, and `$preview`). Threadline correctly rejected it; **no skill or workflow was saved**. The preview is consumed. A corrected recompile would require a new preview for the user to review and approve.

## Acceptance results

- The full 15-case acceptance suite passed, including a chat-sequence test verifying bare “save it” creates nothing, “yes save it” saves the preceding walk statement, day-9 recurrence and exact evidence are preserved, repeated save is idempotent, and “When is my next walk?” returns the stored date.
- Added a separate test confirming unquoted “delete it” is refused as ambiguous while quoted `delete 'It'` removes only the exact title.
- Removed the single erroneous `It` row in the active `data/demo-run` workspace using the new quoted exact-title chat command. Verification shows zero open loops; no other records were deleted.
- No model call was made to repair or retry the invalid workflow. The explicit approved compile was attempted once and its failure is retained in the local egress ledger.

## Limits

This is rule-based contextual intent handling, not general language understanding. If a conversation does not contain a clear assistant save invitation and a preceding statement, Threadline asks the user to restate what should be saved. Workflow generation still depends on valid model output and does not automatically retry or repair invalid DAGs.
