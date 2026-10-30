# Iteration 25: Short confirmations and truthful connector status

**Date:** 2026-10-30
**Status:** Implemented; all 15 acceptance test methods and the production build pass.

## Changes

- Contextual commitment confirmations now accept “yes,” “yes do it,” “do it,” “yes please,” and “go ahead” when the immediately preceding assistant response explicitly invited saving.
- Without a matching invitation, short affirmations do not create memory. Bare “save it” still asks what the user means when there is no saved referent.
- The assistant's save invitation now gives the supported short replies clearly and says what happens if the user says no.
- The Delegate connector studio now distinguishes enabled, handshaken MCP servers from seeded example cards and built-in local tools. Example cards cannot trigger an invalid MCP probe.
- The chat's connector tray shows external MCP count and local built-in tool count separately, with an explanation when there are no verified external servers.
- Removed duplicate connector catalog requests from the Delegate studio refresh loop.

## Verification

The prompt tests cover “yes” and “yes do it” after a walk statement, “do it” after a second statement, and no-context “yes”/“save it” safety. They also verify the exact schedule question “when will i go to walk?” does not create memory without a saved plan. MCP catalog checks distinguish built-in tools from verified external tools.

The full command `python -m unittest discover -s backend/tests -v` passed 15/15. `npm run build`, Python `compileall`, and `git diff --check` passed.

At the time of implementation the active workspace had **9 built-in local tools and 0 verified external MCP servers**. It contains six seeded `app_connector` example records, not live integrations. No WhatsApp, Google Calendar, game, or other external account is connected. This is why the assistant previously showed zero MCP connectors; the new UI explains the distinction instead of counting placeholders as connected.

## Limits

Short confirmations remain deliberately scoped to the immediately preceding Threadline save invitation. Threadline cannot make a third-party connector appear connected until the user configures a real MCP server and its handshake succeeds.
