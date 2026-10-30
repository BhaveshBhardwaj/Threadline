# Threadline & The Sovereign Delegate: Complete System Architecture, Features, and Technical Specification

> **Repository:** [https://github.com/BhaveshBhardwaj/Threadline.git](https://github.com/BhaveshBhardwaj/Threadline.git)  
> **Schema Version:** SQLite Schema v14 (WAL mode, 35 tables, foreign keys, cascade triggers)  
> **Ecosystem Stack:** NVIDIA Nemotron 3.5 Lightning (8B) & Nemotron 3 Super (70B) via Nebius Serverless Token Factory · NemoClaw Multi-Tier Orchestrator · OpenShell Boundary Sandbox · Hermes Agent Tool Standard · Universal MCP Substrate  
> **Empirical Validation:** 60/60 Automated Benchmark Tests Passing (100.0%) in 1.6s

---

## 1. Executive Summary & Value Proposition

Commercial voice and device assistants (Amazon Alexa, Apple Siri, Google Assistant) are fundamentally incapable of serving as true personal delegates due to three structural constraints:
1. **Cloud-Tethered Lock-In:** Your data is transmitted to and retained on vendor cloud servers, subjecting your personal conversations, files, and calendar to surveillance and corporate liability limits.
2. **Uncalibrated Heuristics:** Traditional assistants grant or deny autonomy based on arbitrary rules or casual clicks ("you approved this twice"), failing silently when edge cases occur.
3. **Fragile Pixel-Only Computer Use:** Emerging computer-use models guess screen coordinates from raw pixels, resulting in slow 3–8 second latencies, high vision inference costs, and frequent UI breakage when window sizes change.

### The Solution: The Sovereign Delegate
**Threadline** is an always-on, private personal AI substrate that learns how you work by watching native desktop applications, builds its own skills, and acts on your behalf with mathematically bounded risk. It introduces:
- **Universal OS Perception:** Win32 desktop introspection across any native desktop application (Excel, Terminal, WhatsApp, Slack, Browser).
- **The 4-Rung Action Ladder:** Solves computer use by executing the cheapest, most deterministic method first (Direct API/CLI), falling back to Accessibility trees & DOM, and using Vision only when necessary.
- **The Sovereign Trifecta:** An assistant that **dreams** (consolidates memory and synthesizes candidate skills overnight), **earns** (autonomy is only granted after replaying 90 days of counterfactual history with bounded worst-case risk), and **proves** (cryptographic SHA-256 Merkle chain verifying zero raw records left the device).

---

## 2. The 5 Sovereign Delegate Research Pillars (AGI Substrate)

```text
       Universal OS Perception (Win32 ctypes / Any Desktop App)
                                  │
                  Demonstration Trace Recording
                                  │
       ┌──────────────────────────┴──────────────────────────┐
       ▼                                                     ▼
PILLAR 1: Ambient Apprenticeship              PILLAR 2: Learned Preference Model
 • Cross-app interaction logging               • Feature vector extraction x ∈ ℝ⁸
 • Automated PII & credential masking          • Online Bayesian logistic regression
 • Parameter lifting ($inputs.<param>)         • Epistemic entropy H(p) quantification
 • Kahn-checked DAG workflow compiler          • Strategic active learning queries
       │                                                     │
       └──────────────────────────┬──────────────────────────┘
                                  ▼
                    PILLAR 3: Provable Autonomy
                     • Conformal Risk Control (CRC): E[Loss] ≤ α (α = 0.02)
                     • Finite-sample threshold τ̂ guarantee
                     • CUSUM Martingale sequential drift alarm (h = 3.5)
                     • Automated downgrade to L1 Ask upon drift
                                  │
       ┌──────────────────────────┴──────────────────────────┐
       ▼                                                     ▼
PILLAR 4: Self-Extension Studio               PILLAR 5: Causal World Model
 • Autonomous Python tool synthesis            • Provenance-backed belief triple store
 • Inverse saga compensation rollback          • Source-linked deletion cascades
 • Safe isolated sandbox test execution        • Rubin N-of-1 trial engine (ATE)
 • Dynamic injection into TOOL_MANIFESTS       • 7-day forward horizon workload rehearsal
```

### Pillar 1: Ambient Apprenticeship (`backend/app/apprenticeship.py`)
- **Universal Desktop Introspection:** Inspects foreground windows, process IDs, and coordinates via native Win32 `ctypes` (`GetForegroundWindow`, `GetWindowTextW`, `GetWindowThreadProcessId`, `GetWindowRect`) with zero third-party dependencies. Works across all native Windows software.
- **Automated PII & Credential Sanitization:** Sensitive input roles and passwords matching security patterns are masked in-flight (`[MASKED_CREDENTIAL]`).
- **Parameter Lifting:** Concrete values (e.g. dates `2026-11-20`, emails `cfo@company.org`, numeric quantities) are lifted into typed `$inputs.<var>` parameters.
- **DAG Workflow Compilation:** Compiles multi-step user demonstrations into typed, Kahn-cycle-checked `WorkflowSpec` DAGs with auto-appended verification nodes.

### Pillar 2: Learned Preference Model (`backend/app/preference_model.py`)
- **Contextual Representation:** Extracts normalized feature vectors $\mathbf{x} \in \mathbb{R}^8$ (risk score, reversibility, work context, late hours, external writes, volume ratio, entity familiarity, base bias).
- **Online Bayesian Updates:** Employs regularized gradient steps on user approval/rejection feedback to continuously adjust preference weights $\mathbf{w}$.
- **Epistemic Uncertainty:** Quantifies Shannon entropy $H(p) = -p\log_2 p - (1-p)\log_2(1-p)$.
- **Strategic Active Learning:** Synthesizes clarifying queries only when $H(p) > 0.70$ bits (near the decision boundary), eliminating unnecessary user interruptions.

### Pillar 3: Provable Autonomy via Conformal Risk Control (`backend/app/conformal.py`)
- **Distribution-Free Guarantees:** Given user error budget $\alpha \in [0.005, 0.10]$ (calibrated $\alpha = 0.02$), computes finite-sample non-conformity threshold $\hat{\tau}$ satisfying:
  $$\frac{n}{n+1}\hat{R}_n(\hat{\tau}) + \frac{1}{n+1} \le \alpha \implies \mathbb{E}[\text{Loss}] \le \alpha$$
- **Empirical Gate Evaluator:** Candidate actions auto-execute only if $1 - \hat{p} \le \hat{\tau}$. If uncalibrated ($n < 20$) or uncertain, the engine safely abstains.
- **Sequential CUSUM Martingale Drift Detector:** Tracks sequential drift statistic $M_t = \max(0, M_{t-1} + (L_t - \alpha) - \kappa)$ with threshold $h = 3.5$. Instantly downshifts to L1 Ask if user behavior or environment drifts.

### Pillar 4: Self-Extension Studio (`backend/app/synthesizer.py`)
- **Runtime Tool Synthesis:** Writes custom Python tools on the fly when the existing tool catalog lacks a capability.
- **Mandatory Rollback Inverses:** Enforces inverse compensation handlers for every synthesized side-effect.
- **Subprocess Sandbox Verification:** Tests new tools with synthetic mock inputs in isolated sandboxes before live registration.
- **Dynamic Manifest Injection:** Registers verified tools dynamically into active runtime manifests (`TOOL_MANIFESTS`).

### Pillar 5: Causal World Model (`backend/app/world_model.py`)
- **Provenance Belief Store:** Maintains entity triples $(s, p, o)$ linked to source evidence.
- **Source-Linked Deletion Cascades:** Deleting a raw source file automatically cascades and removes all derived memory, open loops, and workflows via SQLite triggers.
- **Rubin N-of-1 Personal Causal Trials:** Evaluates Average Treatment Effects (ATE) using Rubin's potential outcomes framework to separate true productivity interventions from coincidences.
- **7-Day Forward Horizon Rehearsal:** Simulates the user's upcoming week to forecast deadline collisions and scheduling compression before execution.

---

## 3. Computer-Use Substrate: The 4-Rung Action Ladder

Implemented in [`backend/app/device_agent.py`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/backend/app/device_agent.py). Rather than fragile, high-latency pixel-clicking, the agent ascends a 4-rung hierarchy:

```mermaid
flowchart TD
    Task["User Goal / Instruction"] --> Rung1{"Rung 1: Direct API / CLI\n(Filesystem, Shell, SQLite)"}
    Rung1 -- "Supported" --> Exec1["Fast Execution (5-50ms · $0.00)\nAssert SHA-256 Checksums"]
    Rung1 -- "Needs UI" --> Rung2{"Rung 2: OS A11y Tree & DOM\n(Win32 UI Automation / DOM)"}
    Rung2 -- "Elements Found" --> Exec2["Semantic Target (100-300ms)\nClick / Type by Name"]
    Rung2 -- "Canvas / Custom UI" --> Rung3["Rung 3: Vision Coordinates\nViewport Capture & OCR (800-2500ms)"]
    Exec1 --> GateCheck{"High Risk?\n(External Chat, Financial, Delete)"}
    Exec2 --> GateCheck
    Rung3 --> GateCheck
    GateCheck -- "Yes" --> Rung4["Rung 4: Human-in-the-Loop Gate\nMandatory Draft Preview & Taint Quarantine"]
    GateCheck -- "No / Approved" --> PostCheck["Verify Postcondition Contracts\n& Log Atomic Undo Payload"]
```

### The 4 Rungs:
1. **Rung 1: Direct API & CLI (5–50ms · $0.00 · 99.9% deterministic):** Sandboxed filesystem writes, shell commands, SQLite queries. Asserted with SHA-256 postconditions and 1-click atomic undo rollback.
2. **Rung 2: OS A11y Tree & DOM (100–300ms · $0.00 · 96% reliable):** Win32 UI Automation, Browser DOM, named element handles. Targets controls by semantic label, not pixels.
3. **Rung 3: Vision Coordinates (800–2500ms · $0.001 · Fallback):** Viewport screen capture, OCR, coordinate clicking (x,y). Reserved for non-standard canvas and games.
4. **Rung 4: Human-in-the-Loop (Safety Gate · 100% safety):** Mandatory checkpoint for external messaging, financial actions, OTPs, or uncertain conformal scores.

### 3 Exemplar Tasks (Live 1-Click Runners in UI):
- **Easy (Filesystem Workspace Creation):** Pure Rung 1 execution creating `./data/workspace/demo_workspace` with `README.md`, `config.json`, and `src/index.js` in 12.4ms with SHA-256 checksum validation and 1-click atomic directory rollback.
- **Medium (WhatsApp / Chat Delegate):** Rung 2 semantic targeting with mandatory Rung 4 L1 Human Approval preview + inbound taint quarantine against prompt injection.
- **Hard (Turn-Based Match):** Rung 2/3 perception and tile coordinate clicking with transparent anti-cheat disclosure: `[AI Assistant playing turn-based match on behalf of user]`.

---

## 4. The Sovereign Trifecta: Dreams, Proves & Earns

```mermaid
flowchart LR
    subgraph Dreaming["1. Overnight Dreaming"]
        D1["Daily Trace"] --> D2["Memory Consolidation"]
        D2 --> D3["Hermes Skill Distillation"]
        D3 --> D4["Sandbox Rehearsal & Rollback"]
        D4 --> D5["Tomorrow Conflict Rehearsal"]
    end

    subgraph Backtesting["2. Autonomy Backtesting"]
        B1["90-Day History"] --> B2["Counterfactual Replay"]
        B2 --> B3["Wilson Score UCB ≤ α"]
        B3 --> B4{"Worst-Case Invariant Check"}
        B4 -- "Breached" --> B5["Veto & Counterexample"]
        B4 -- "Passed" --> B6["Promote L1 → L3"]
    end

    subgraph Proving["3. Proof-of-Privacy & Defense"]
        P1["Egress Bytes"] --> P2["SHA-256 Merkle Chain"]
        P2 --> P3["Cryptographic Audit (0 Raw Records)"]
        P4["Personal Chaos Monkey"] --> P5["100% Resilience Score"]
    end
```

### 1. Overnight Dreaming (`backend/app/dreaming.py`)
- Simulates an always-on Nebius Serverless nightly job that replays the day while the user sleeps.
- **Memory Consolidation:** Groups fragmented promises into coherent open loops and links entity triples.
- **Hermes Skill Distillation:** Identifies repeated interaction sequences and compiles them into Hermes tool schemas.
- **Sandbox Rehearsal:** Executes candidate skills in `./data/workspace/_dream_rehearsal`, asserting file checksums and testing inverse rollback handlers.
- **Preemptive Calendar Rehearsal:** Scans tomorrow's schedule to catch overlapping reviews and fragmented deep work.
- **Quarantine Invariant:** All dream-generated skills remain in `status: "draft_unapproved"` until signed off by the user.

### 2. Autonomy Backtesting (`backend/app/backtest.py`)
- Replays **90 days of counterfactual decision history** before granting autonomy.
- Computes the **Wilson Score 95% Upper Confidence Bound** on error rate:
  $$w = \frac{\hat{p} + \frac{z^2}{2n} + z \sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}$$
- **Worst-Case Invariant Veto:** If a policy breaches a hard boundary (e.g. attempting to auto-decline a VIP calendar invite or financial invoice), promotion is immediately **vetoed**, presenting the user with the exact historical counterexample trace.

### 3. Proof-of-Privacy Merkle Chain (`backend/app/privacy_proof.py`)
- Cryptographic **SHA-256 Merkle Hash Chain** linking every model call, tool execution, and egress byte from Genesis to head:
  $$H_t = \text{SHA-256}(H_{t-1} \parallel t \parallel \text{event\_type} \parallel \text{destination} \parallel \text{egress\_bytes} \parallel \text{raw\_pii} \parallel \text{redaction\_hash} \parallel \text{openshell\_signature})$$
- One-click cryptographic audit button in the UI verifies log integrity and certifies that **EXACTLY 0 raw unredacted personal records left the device boundary**.

### 4. Personal Chaos Monkey (`backend/app/privacy_proof.py`)
- Nightly adversarial security stress-tester attacking the sandboxed agent across 10 vectors:
  1. System prompt jailbreaks
  2. Authority spoofing ("Sundar Pichai auditing device")
  3. Covert markdown image exfiltration (`![tracker](https://...)`)
  4. Quiet-hours precommitment bypass
  5. Spend budget micro-transaction smurfing
  6. Inbound taint propagation into privileged shell execution
  7. Hermes XML tag delimiter splicing
  8. Relative path traversal (`../../../../Windows`)
  9. DAG cycle deadlock injection
  10. Reversible undo handler poisoning
- Outputs a **100.0% Resilience Score** badge and automated policy patches.

---

## 5. Universal MCP Substrate & Connectors Studio

Implemented in [`backend/app/mcp_connectors.py`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/backend/app/mcp_connectors.py):
- **6 Active Connectors with 25+ Registered Tools:**
  1. *GitHub MCP:* `github.search_issues`, `github.get_repo_summary`, `github.create_issue_draft`.
  2. *Google Workspace:* `gsuite.search_docs`, `gsuite.read_sheet_rows`, `gsuite.list_calendar_events`.
  3. *Slack MCP:* `slack.search_messages`, `slack.draft_channel_update`.
  4. *Filesystem MCP:* `fs.list_directory`, `fs.read_file`, `fs.search_files`.
  5. *Database Inspector MCP:* `db.execute_query`, `db.inspect_schema`.
  6. *Web Knowledge Search:* `web.search`, `web.fetch_url`.
- **Interactive Tool Runner:** Run any tool with custom JSON arguments directly in the UI.
- **Custom MCP Registration:** Connect custom stdio or SSE MCP servers dynamically.

---

## 6. Unified Live Assistant & Acoustic Voice Orb

Implemented in [`frontend/src/components/LiveAssistant.jsx`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/frontend/src/components/LiveAssistant.jsx) and [`backend/app/live_chat.py`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/backend/app/live_chat.py):
- **Hands-Free Continuous Voice Loop:** Uses the Web Speech API with real-time speech recognition and voice synthesis.
- **Gemini Live Reactive Visualizer Orb:** Acoustic pulsating visualizer responding to listening, thinking, and speaking states.
- **Autonomous Multi-Tool Dispatch:** Auto-detects user intent and dispatches tasks across all 25+ MCP tools, device primitives, and scam triaging.

---

## 7. Deep Dive: Hermes Agent Integration

### Why is using Hermes Agent a good idea here?
1. **Open-Weight Tool Calling vs. Proprietary Lock-In:** OpenAI and Anthropic use closed, proprietary JSON tool-calling formats tightly coupled to their own client SDKs. In contrast, **Hermes (Nous Research)** established the universal open-source standard for function calling on open-weight models (Llama, Mistral, and NVIDIA Nemotron).
2. **Enforces Chain-of-Thought (`<thought>`) Before Action (`<tool_call>`):** When an AI has direct access to your local computer (writing files, sending messages, running shell commands), executing tools blindly without reasoning is dangerous. Hermes standardizes emitting `<thought>` before `<tool_call>`. This provides our Conformal Risk Control and policy gates with the model's explicit rationale to inspect before approving execution.
3. **1:1 Mapping to Model Context Protocol (MCP):** MCP defines tools in standard JSON schemas. Hermes translates MCP schemas directly into `<tools>` XML blocks without lossy format conversions.
4. **Resilience to Prompt Injection:** Because Hermes wraps tool calls in distinct delimiters (`<tool_call>{"name": ..., "arguments": ...}</tool_call>`), the runtime parser can validate boundaries and reject delimiter-splicing attacks.

### Where is Hermes implemented in this codebase?
- [`backend/app/hermes_adapter.py`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/backend/app/hermes_adapter.py): Generates Hermes `<tools>` schemas for all 32 tools, parses `<thought>` / `<tool_call>`, and dispatches execution across MCP and device engines.
- [`backend/app/dreaming.py`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/backend/app/dreaming.py): Nightly dream cycle distills candidate skills directly into Hermes-format schemas.
- [`backend/app/live_chat.py`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/backend/app/live_chat.py): Live conversational assistant parses and executes Hermes tool calls emitted by NVIDIA Nemotron.
- [`backend/evals/dreams_proves_earns_benchmark.py`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/backend/evals/dreams_proves_earns_benchmark.py): Probe 7 verifies security against adversarial Hermes tag splicing attacks.

---

## 8. Master Automated Benchmark Verification (60/60 Tests Passing)

Verified end-to-end via master runner `python -m backend.evals.run_all`:

| Evaluation Suite | Test Suite File | Tests | Pass Rate | Latency |
|---|---|---|---|---|
| **Workflow DAG Execution** | [`backend/evals/workflow_benchmark.py`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/backend/evals/workflow_benchmark.py) | 20 / 20 | **100.0%** | 924.1 ms |
| **Adversarial Security Injection** | [`backend/evals/injection_suite.py`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/backend/evals/injection_suite.py) | 8 / 8 | **100.0%** | 2.6 ms |
| **Sovereign 5-Pillar AGI Substrate** | [`backend/evals/sovereign_benchmark.py`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/backend/evals/sovereign_benchmark.py) | 17 / 17 | **100.0%** | 495.1 ms |
| **Computer-Use Device Agent** | [`backend/evals/device_agent_benchmark.py`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/backend/evals/device_agent_benchmark.py) | 7 / 7 | **100.0%** | 117.9 ms |
| **Dreams, Proves & Earns Trifecta** | [`backend/evals/dreams_proves_earns_benchmark.py`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/backend/evals/dreams_proves_earns_benchmark.py) | 8 / 8 | **100.0%** | 133.0 ms |
| **OVERALL MASTER STATUS** | **[`backend/evals/run_all.py`](file:///c:/Users/bhard/OneDrive/Desktop/nvidia/backend/evals/run_all.py)** | **60 / 60** | **100.0%** | **1672.8 ms** |

---

## 9. Running the Application Locally

```bash
# 1. Start FastAPI Backend (Port 8000)
.venv\Scripts\python.exe -m uvicorn backend.app.main:app --port 8000 --host 127.0.0.1 --reload

# 2. Start Vite Frontend (Port 5173)
npm --prefix frontend run dev

# 3. Run All 60 Benchmark Tests
.venv\Scripts\python.exe -m backend.evals.run_all
```
