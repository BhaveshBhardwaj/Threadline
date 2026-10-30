# Iteration 26: Conversational schedule edits

## Change

The chat adapter now recognizes a clear monthly-date correction such as “change 15 to 20”. It resolves the target from the immediately relevant schedule lookup in the current conversation, with a unique matching monthly commitment as a safe fallback. It updates that loop's recurrence and next date in place, keeps the loop ID and title, appends the user's correction as evidence, and records an activity entry. If more than one candidate matches, Threadline asks which one to edit; it does not create a new commitment.

## Acceptance

- A saved day-15 walk can be looked up and changed to day 20 in the same conversation.
- The existing loop ID and title remain, the next date and recurrence rule change, and the loop count stays one.
- The correction is retained in the loop evidence.
- The conversation replay test passes against an isolated SQLite database.

## Known limits

This iteration handles numeric monthly day changes in the form “change N to M”. It does not yet cover free-form recurrence edits, weekly changes, or resolving multiple similar schedules by semantic similarity. Ambiguous day matches fail safely and request clarification.
