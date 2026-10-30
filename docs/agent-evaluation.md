# Threadline agent capability and standards assessment

**Assessment date:** 2026-10-30
**Purpose:** Separate implemented safeguards from prototypes and define what “near AGI” would actually require. This is an engineering gap assessment, not a certification.

## Conclusion

“Near AGI” is not a software standard or a capability demonstrated by this repository. Threadline is currently a local-first personal information and constrained workflow prototype. It has durable SQLite memory, source evidence, local action controls, an opt-in Nemotron planner path, and a real MCP client for configured servers. It does not reliably perform arbitrary user tasks, continuously learn from desktop behavior, or control WhatsApp, calendars, games, and devices out of the box.

This iteration fixes two observed failures: a simple recurring commitment can be saved from chat, and a user-demand workflow request produces an in-chat preview. It also removes the legacy canned connector/device success paths. A disposable local MCP server completed a real protocol handshake and confirmed call through the API. Planning through Token Factory, a third-party MCP service, and a real account action have not been demonstrated in this iteration.

## Capability status

| Capability area | Current evidence | Status and gap |
|---|---|---|
| Persistent memory | SQLite stores sources, loops, skills, workflow definitions/runs, approvals, and receipts; chat capture deduplicates the tested monthly event | Implemented for this local database. Not encrypted by the app; cross-table deletion is incomplete. |
| Memory provenance | Imported loop evidence and source references | Partial. Direct chat captures quote the user message but are not a general versioned belief/provenance graph. |
| User-defined workflows | One chat message creates a local preview. User confirms planner egress; typed plan is validated and saved if model response passes | Preview path tested. Live plan generation/quality unverified. Tool set is bounded by registered manifests. |
| Tool interoperability | MCP stdio, Streamable HTTP, and legacy SSE client transports, schema discovery, argument validation, explicit call consent, egress receipt | Code implemented. No third-party account/server handshake verified during this iteration. Python MCP SDK v1 is pinned for the Python 3.10 local environment and targets the 2025-11-25 protocol era; MCP 2026-07-28 stateless discovery is not implemented. |
| WhatsApp/calendar/game | User demand can be routed to a connected MCP workflow; without a relevant verified connector, chat says unavailable | No bundled integrations or authenticated accounts. No external action is claimed successful. |
| Demonstration learning | UI-guided trace start/event/stop and a synthesized workflow draft path | Prototype only. No passive OS-wide event capture; current UI event buttons can feed example events. No reliable arbitrary GUI replay. |
| Autonomous operation | Local process worker watches imports and creates daily review data while running | Not a cloud service; no Nebius Serverless scheduler. External actions still require explicit approval. |
| Hermes | Hermes-compatible XML tool-call parser | Not upstream Hermes Agent; no verified Hermes Agent runtime integration. |
| OpenShell | Separate installation/policy evidence and runbook | Not the app's own process boundary. WSL/Docker setup is environment-specific; app does not attest every tool call ran inside it. |
| General intelligence | No broad task benchmark, environment suite, transfer benchmark, long-horizon reliability evaluation, or independent verifier | Not demonstrated. Avoid “near AGI,” “any task,” “learns by watching,” “mathematically provable,” and “fully autonomous” as product claims. |

## Risk-framework mapping

NIST AI RMF and its Generative AI Profile are voluntary risk-management resources organized around governing, mapping, measuring, and managing AI risks. Threadline's current alignment is partial:

| NIST function | Present controls | Needed for a stronger claim |
|---|---|---|
| Govern | SRS, user-controlled approvals, visible local policy settings | Named owners, release/change governance, incident process, and documented risk acceptance. |
| Map | Local-vs-remote data flow is documented; workflow manifests identify tools and egress | Threat model for each MCP server/account, sensitive-data inventory, abuse cases, and dependency trust review. |
| Measure | Local API/build checks, limited synthetic eval scripts, egress receipts | Repeatable extraction/planning success metrics, prompt-injection and tool-misuse suite, failure/recovery rates, latency/cost data, adversarial testing. |
| Manage | Per-call MCP approval, input schema validation, restricted stdio, endpoint rules, local action caps | OAuth least privilege, token rotation, permission revocation, runtime isolation verified for every tool, robust rollback/idempotency, emergency stop tested end to end. |

NIST AI RMF and the GenAI Profile are not agent capability certifications. References: [NIST AI RMF](https://www.nist.gov/itl/ai-risk-management-framework), [NIST AI 600-1 GenAI Profile](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf).

## Agent security review

The OWASP Top 10 for Agentic Applications 2026 describes agent-specific threats including goal hijacking, tool misuse, identity/privilege abuse, supply-chain risk, unexpected code execution, memory poisoning, cascading failures, and human-agent trust exploitation. Threadline has architectural mitigations for some, but no comprehensive audit:

- **Tool misuse / excessive agency:** model output cannot invent a registered tool; external MCP calls require explicit per-call consent. Still needs red-team tests against deceptive tool descriptions and argument payloads.
- **Identity and privilege:** credentials are environment-variable references rather than config values. OAuth scopes, account identity isolation, secure secret rotation, and delegated token lifecycle are absent.
- **Supply chain:** stdio commands are allowlisted by basename and run from a confined working directory. This is not binary pinning or a full process sandbox. Remote MCP server software remains user-trusted.
- **Prompt and memory poisoning:** no source trust labels or instruction/data separation policy is enforced throughout every workflow. Imported content must be considered untrusted.
- **Unexpected code execution:** workflow schema rejects arbitrary code nodes, but separate prototype modules include generated-tool concepts and need independent review before exposure to model output.
- **Cascading failures / trust exploitation:** external side effects require approval, but exactly-once semantics are not guaranteed around process crashes; UI consent can still be socially engineered.

See [OWASP Top 10 for Agentic Applications 2026](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/) and [OWASP GenAI Security Project](https://genai.owasp.org/initiative/owasp-top-10-for-large-language-model-applications/). The assessment is a code-informed checklist, not an OWASP audit.

## MCP compatibility and security

Current connector code uses the official Python SDK v1 and the initialize/list-tools session model. It targets MCP protocol revisions through 2025-11-25. The current 2026-07-28 MCP release removes initialize/session lifecycle in favor of stateless requests and `server/discover`; adopting it requires a Python 3.11+ SDK v2 migration plus compatibility tests. The current client will not interoperate with servers that require only the newer stateless protocol.

Connector transport validation, TLS requirement for non-loopback HTTP, environment-name credential references, tool schema validation, per-call approval, and exact egress logging are application controls. They do not verify remote server code, DNS behavior, authorization scopes, or all security requirements of MCP. See the [MCP 2026-07-28 release notes](https://blog.modelcontextprotocol.io/posts/2026-07-28/) and [Python SDK protocol versions](https://py.sdk.modelcontextprotocol.io/protocol-versions/).

## “Any task” maturity ladder

A responsible path toward broader task coverage is measurable increments:

1. **Capture:** chat creates the intended local memory object and reports a durable receipt. Tested here for a monthly recurrence example.
2. **Plan:** one message creates a typed plan; schema, permissions, dependencies, and failure behavior validate before execution. Preview implemented; live model quality pending.
3. **Connect:** each connector performs current-protocol negotiation, least-privilege authorization, health checks, and explicit disconnect/revoke. Partial; current MCP client is behind latest spec and no account is configured.
4. **Act:** the user sees the destination and exact effect, approves, then sees an independently checked result. External per-call consent/receipt implemented; end-to-end account actions pending.
5. **Learn:** a recorded task produces a draft skill, which is tested on held-out inputs and approved by the user. Manual trace prototype only; robust capture/replay/evaluation missing.
6. **Operate:** durable scheduling, retries, cancellation, rollback, logs, and recovery survive process restart and external partial failure. Partial local checkpointing; no verified always-on hosted runtime.

A later release should require a task suite spanning apps and task types, held-out demonstrations, success/partial/failure labels, safe-abort correctness, side-effect duplication rates, and human intervention rates. Do not claim general competence from a tool count or a small workflow benchmark.
