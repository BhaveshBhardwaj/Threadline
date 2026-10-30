# Threadline

**A local-first personal assistant for persistent memory and user-defined workflows.**

Threadline captures commitments from selected notes, email files, and calendar files; links each commitment to its evidence; and provides reusable local skills. Users can describe a workflow in chat, inspect the minimized planner request, approve model egress, then inspect, simulate, and separately approve a workflow run. The runtime only dispatches registered tools. It is a constrained assistant, not AGI.

## What works today

- Import pasted text, `.txt`, `.md`, `.csv`, `.log`, `.eml`, and `.ics`; store sources and open loops in local SQLite.
- Capture a commitment directly in chat, including simple daily, weekly, and monthly recurrence. A chat request ID prevents duplicate writes on retries.
- Review, search, correct, dismiss, and complete open loops; inspect source evidence and export local workspace data.
- Run the built-in Commitment scan, Daily reset, and Follow-up draft skills.
- Create a one-off workflow or reusable skill from one chat message. Threadline shows the exact planner payload; users approve sending it to Nebius. A compiled workflow is validated, versioned, and stored locally. Its run has a separate simulation and approval step.
- Create local reminders, unsent drafts, and downloadable calendar `.ics` exports. The app does not send email or make external account changes by default.
- Set per-action autonomy, review the shadow predictor, pause local automatic actions, set caps, and undo eligible local actions. User feedback never changes autonomy without the user.
- Review model and confirmed MCP egress receipts. External MCP call arguments are recorded after the user approves them.
- Configure an actual MCP server over Streamable HTTP, legacy SSE, or allowlisted stdio. A connector is marked active only after a successful protocol handshake and tool discovery. External calls require approval.
- Use browser speech recognition/synthesis where supported. The chat adapter is Hermes-compatible in format; it does not run the upstream Hermes Agent runtime.
- Record a guided demonstration trace and inspect a generated workflow draft. This prototype does not continuously observe all OS actions or reliably replay arbitrary applications.

The full feature inventory and limits are in [docs/features.md](docs/features.md). The current requirements and acceptance evidence are in [docs/SRS.md](docs/SRS.md).

## What is not connected

No WhatsApp, Google Calendar, Outlook, game, or desktop-control integration is bundled or authenticated. Configure a compatible real MCP server in Connector Studio first. The app will not claim that a message was sent, an event was added to an account, or a game was played without a verified tool call. The workflow compiler and live chat model path have not been evaluated for reliable general task completion. Do not use Threadline as an unsupervised general computer-use agent.

The SQLite database is not encrypted by the app. Pattern-based redaction can miss personal details. Data sent to a model or MCP server leaves the local host; review the exact payload first. Public demo mode is intended for synthetic data only.

## Local development

Requirements: Python 3.10+, Node.js 20+, and npm.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload --port 8000
```

In another terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Local extraction and local memory work without a model key. To enable Nemotron, copy `.env.example` to `.env`, set `NEBIUS_API_KEY`, and restart the API. Never commit `.env`. Threadline uses Nebius Token Factory's OpenAI-compatible API with NVIDIA Nemotron 3.5 Lightning and Nemotron 3 Super; check the current [Nebius NVIDIA Nemotron model catalog](https://nebius.com/services/token-factory/models/nvidia-nemotron-models-inference) for availability.

Run the isolated local acceptance suite with `python -m unittest discover -s backend/tests -v`. It uses temporary databases and does not contact external services. See the [test guide](docs/testing.md) for coverage and limitations.

## Docker

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Open `http://localhost:8000`. The container binds to loopback and persists SQLite data under `./data/`. The disposable demo configuration is `docker compose -f docker-compose.demo.yml up --build`; do not add personal records to a hosted demo.

## MCP connector setup

Use **Connector Studio** to enter a connector ID, display name, transport, and JSON config. Remote MCP servers must use HTTPS. Store credential references as environment variable names, never as raw tokens in connector config. The stdio transport only launches command names listed in `THREADLINE_MCP_STDIO_ALLOWLIST`, and its working directory is confined to Threadline's workspace. Registration performs a real MCP handshake; a failed handshake leaves the connector disconnected.

A successful handshake proves protocol connectivity and tool discovery only. It does not certify a third-party server's security or grant hidden OAuth access. Inspect the tool's exact arguments and explicitly approve each external call.

## NVIDIA, Nebius, and runtime boundaries

NVIDIA Nemotron models provide optional extraction and workflow planning through Nebius Token Factory. The confirmed request payload and response status are stored in the local egress ledger. The local application does not itself run inside OpenShell; OpenShell policy verification is a separate deployment artifact described in [the runbook](infra/nemoclaw/README.md). Hermes is not installed as the agent runtime. Nebius Serverless is not currently scheduling the local worker.

The app includes workflow validation, checkpoints, local approval controls, and a real MCP client. It does not provide arbitrary code execution, a general computer-use driver, autonomous connector setup, continuous passive learning, exactly-once external side effects, or AGI-level capabilities. See [the workflow runtime guide](docs/agent-os/workflow-runtime.md) and [the standards assessment](docs/agent-evaluation.md).

## Architecture

```text
React / Vite
  -> FastAPI
     -> SQLite (source memory, loops, skills, approvals, receipts)
     -> local import and review worker
     -> local parsers and extraction
     -> explicit preview/confirmation -> Nebius Token Factory
     -> explicit confirmation -> configured MCP server
     -> validated workflow runner with durable local checkpoints
```

Database schema changes use SQLite `user_version` migrations. Key modules are organized by feature under `backend/app/`; UI components live under `frontend/src/`.

## Documentation

- [Feature guide](docs/features.md)
- [Software Requirements Specification](docs/SRS.md)
- [Architecture](docs/architecture.md)
- [Agent standards and capability assessment](docs/agent-evaluation.md)
- [Workflow runtime](docs/agent-os/workflow-runtime.md)
- [Research notes](docs/research.md)
- [Iteration records](docs/iterations/)
- [OpenShell/NemoClaw runbook](infra/nemoclaw/README.md)

## Installable app

The frontend is also an installable Progressive Web App (PWA). On a supported browser, open the hosted HTTPS URL and choose **Install app**; on iPhone/iPad, use Safari's Share menu and **Add to Home Screen**. Localhost is supported for development. The PWA is the same UI and backend, not a separately packaged native app. Its service worker caches the app shell/static assets only and never caches `/api/` responses. Keep the Threadline backend reachable; memory, actions, imports, workflows, and connectors do not work offline.
