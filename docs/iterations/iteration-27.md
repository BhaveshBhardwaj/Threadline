# Iteration 27: Live Assistant tools and reliable edits

## Changes

- Added a Live Assistant Agent Lab menu that opens skill capture, workflows, connector setup, computer-use, earned autonomy, preferences, synthesizer, world model, and audit modules.
- Added a unified tool runner in the assistant. It selects from all registered built-in tools and only MCP tools discovered from enabled servers that completed a handshake. Users can inspect tool descriptions, risk/side-effect labels, and JSON arguments. Every run requires a visible user approval, and the API independently blocks unconfirmed writes and external calls.
- Expanded chat memory edits. Clear changes can update a matching monthly, weekly, or one-time schedule in place. Session schedule lookups scope pronouns such as “it”; explicit item names narrow matches. Ambiguous, invalid, past, or unmatched changes do not create a new loop.
- Added acceptance coverage for follow-up changes, ambiguous matches, and the tool runner approval gate.

## Acceptance results

- 18 isolated backend acceptance tests pass.
- Frontend production build passes.
- `git diff --check` passes for the changes in this iteration.
- Tests make no live MCP calls and do not claim that any external connector is configured.

## Limits

The dropdown exposes the actual registered tools; it does not invent connectors or bypass their capabilities. External apps require an enabled MCP server and successful handshake. The tool runner currently expects users to supply tool arguments as JSON. Natural-language chat edits cover common schedule changes; arbitrary edits still require structured clarification rather than guessing. Skill capture opens the existing guided Apprenticeship screen; it does not silently record desktop behavior in the background.
