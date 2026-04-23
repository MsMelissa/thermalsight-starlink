# Day 7 v3 — Operational Dashboard (Pandora-Hybrid Architecture)

**Status:** Ready to implement. Replaces v2 (SUPERSEDED) and V1 (SUPERSEDED).
**Budget:** 12 hours across two 6-hour sessions.
**Runtime:** Windows-native Isaac Sim 5.1.0 + WSL2 FastAPI service + Chrome (React dashboard).
**Author:** Mel Torres | CMU 12-831 + HelioViews.ai | April 2026
**Supersedes:** `day7-dashboard-specs-v2-SUPERSEDED.md`

---

## 1. Context

Day 7 v2 attempted a native `omni.ui` extension inside Isaac Sim. That architecture hit four distinct Kit 107.3 quirks across 8 hours of debugging (see `day7-retrospective.md`). The path was abandoned, reverted cleanly, and the repo returned to Day 6 baseline (commit `f13b24a`, 82 tests passing).

v3 switches to a **Pandora-hybrid** architecture inspired by NVIDIA's GTC 2026 reference session "Develop AI-Powered Operational Dashboards for Digital Twin Applications" (`gtc26-dlit81650`). That session demonstrates a React frontend + Kit backend pattern using NVIDIA's Omniverse Kit App Streaming (OVAS) stack.

v3 takes the **architectural shape** of Pandora while swapping the transport layer for something local-deployable:

- **Isaac Sim window** renders the 3D scene natively (same as Days 1-6).
- **`starlink_windows.py`** writes structured events to `results/events.jsonl` using the same `{event_type, payload}` wire format NVIDIA's livestream messaging extension uses.
- **FastAPI service on :8100** tails `events.jsonl` and streams events over Server-Sent Events (SSE).
- **React dashboard in Chrome** subscribes to SSE and renders six panels.

Operator sees two windows side by side: simulation runtime (Isaac Sim) on the left, operator-facing dashboard (Chrome) on the right. For the demo video, OBS captures both.

## 2. Why This Architecture

**Licensing.** OVAS is available under the **NVIDIA Developer Program** (the free credential used to pull Isaac Sim 5.1.0 containers in Day 1). The "NVIDIA AI Enterprise Supported" and "NVIDIA Omniverse Enterprise Supported" badges on the NGC collection page indicate paid support tiers, not access gating. No paid enterprise license is required to *use* OVAS containers under the Developer Program.

**Deployment requirements.** Per NVIDIA's OVAS Requirements page (https://docs.omniverse.nvidia.com/ovas/latest/deployments/infra/requirements.html), a functional OVAS deployment requires:

- Kubernetes 1.29 cluster
- Worker nodes on Ubuntu 22.04 (no other Linux supported)
- Three separate node pools: System (4+ vCPU, 8Gi+ RAM), Memcached (4+ vCPU, 8-16Gi+ RAM), GPU (8-16+ vCPU, 32-64Gi+ RAM, RTX GPU, NVIDIA GPU Operator installed via Helm)
- L4 network load balancers (MetalLB for on-prem)
- L7 load balancers (AWS ALB or equivalent)
- Five Helm charts deployed in order with CRD cross-dependencies

Bringing up this stack from zero is realistically a 25-40 hour first-time effort and does not advance the PID + OODA logic comprising the CMU deliverable's evaluation criteria. v3 therefore adopts OVAS's wire format without adopting OVAS's full Kubernetes deployment path — the Day 8 migration target from spec §8 is a transport swap with zero application-code changes, using the local `nvcr.io/nvidia/omniverse/usd-viewer:109.0.2` container plus the `web-viewer-sample` reference pattern (sidesteps full OVAS Kubernetes bring-up).

**Three verified local-install references inform the Day 7 design:**

1. **`C:\isaacsim\standalone_examples\api\isaacsim.simulation_app\livestream.py`** — NVIDIA's official sample for standalone Python + livestream in Isaac Sim 5.1.0. Uses `omni.services.livestream.nvcf`, not the WebRTC browser client. Confirms: stock 5.1.0 Windows is not wired for browser-WebRTC out of the box. Browser streaming requires either the Isaac Sim WebRTC Streaming Client desktop app (not a browser) or the full OVAS Kubernetes deployment cited above.

2. **`C:\isaacsim\extscache\omni.kit.livestream.messaging-1.1.1\omni\kit\livestream\messaging\scripts\extension.py`** — the messaging extension's full source. API surface: `register_event_type_to_send(name)` + push to `omni.kit.app.get_app().get_message_bus_event_stream()`. Wire format: `{"event_type": str, "payload": dict}`. v3 adopts this wire format verbatim so the Day 8 Kit App Streaming migration can swap SSE for Kit livestream with zero schema change.

3. **`test_livestream_messaging.py`** (same extension) — confirms the wire format with a worked example. `{"event_type": "SetColor", "payload": {"diffuse": [0.0, 1.0, 0.0]}}` is the shape. Our events match this shape exactly.

The SSE-bridge pattern (FastAPI + React EventSource) is a battle-tested transport choice. Zero Kit-API unknowns at runtime. Zero Kubernetes. Zero paid licensing. All pieces independently testable.

## 3. What Ships

Six panels, consistent with v2's operator-vs-engineering two-layer view:

### Operator View (plain-English, non-technical audience)

1. **Drone Status** — current phase in operator language:
   - `PATROL` → "Routine Scan"
   - `INVESTIGATE` → "Checking Hotspot"
   - `RETURN` → "Returning to Base"
   - State pill uses functional tokens: green for PATROL, amber `#E8A317` for INVESTIGATE, slate `#1D6F85` for RETURN.

2. **Spatial Telemetry** — current aisle the drone is in, updated live from drone X-position using Day 6 `WaypointRouter.current_aisle()` geometry. Display: "Aisle 1" / "Aisle 2" / "In transit."

3. **Live Temperature** — rack_11 reading (or whichever rack is currently the hottest). Large numeric display. Color swap at 85°C threshold: green `#76B900` normal, critical red `#C8102E` above.

4. **Safety & Hazard Log** — scrolling list of ThermalAlert events. Most recent at top. Each entry: timestamp, rack ID, temperature, severity chip. Critical entries get the red background, normal entries get the slate `#1D6F85` surface color.

### Engineering Diagnostics (collapsed by default — for CMU evaluators)

5. **Mission Clock** — simulation time elapsed, OODA cycle counter, total anomaly count.

6. **Agent Diagnostics** (Day 8 scaffold — must ship Day 7 per v2 contract) — five components, four methods. See §7.

### Color palette (hard-coded; do not let Claude Code alter)

- `#002F3D` — strategic deep
- `#727171` — rigor gray
- `#76B900` — NVIDIA green (normal state)
- `#E8A317` — amber (investigate)
- `#1D6F85` — slate (return / surface)
- `#C8102E` — critical red
- `#0E4555` — surface dark
- `#F2F2F2` — text light

## 4. Event Schema

All events use the `{event_type, payload}` wire format matching `omni.kit.livestream.messaging`'s wrapper schema (verified against `test_livestream_messaging.py` line 75-78).

### 4.1 `thermal_alert`

Emitted by `DecideModule` on every PATROL→INVESTIGATE transition. Payload is a direct serialization of `thermalsight_ooda.alerts.ThermalAlert` (already exists in repo).

```json
{
  "event_type": "thermal_alert",
  "payload": {
    "timestamp": 45.0,
    "location": "Row C Aisle 2",
    "rack_id": "rack_11",
    "temperature_c": 86.1,
    "severity": "CRITICAL",
    "drone_id": "drone0",
    "ooda_cycle_id": 1
  }
}
```

### 4.2 `phase_change`

Emitted on every OODA phase transition.

```json
{
  "event_type": "phase_change",
  "payload": {
    "timestamp": 60.0,
    "from": "INVESTIGATE",
    "to": "RETURN",
    "ooda_cycle_id": 1,
    "reason": "dwell_complete"
  }
}
```

### 4.3 `telemetry`

Emitted at 2 Hz (every 25 physics steps at 50Hz). Dashboard uses this to update live temperature + spatial panels without flooding the event stream.

```json
{
  "event_type": "telemetry",
  "payload": {
    "timestamp": 45.0,
    "drone_position": [1.22, 1.04, 1.29],
    "current_aisle": 2,
    "hot_rack": {"id": "rack_11", "temperature_c": 86.1},
    "ambient_f": 101.4,
    "phase": "PATROL"
  }
}
```

### 4.4 `agent_diagnostic`

Day 7 scaffold. `starlink_windows.py` emits ONE event of this type per INVESTIGATE start — the `set_state` hook from v2 contract. Day 8 adds the remaining methods.

```json
{
  "event_type": "agent_diagnostic",
  "payload": {
    "timestamp": 45.0,
    "state": "INITIATING_EVALUATION",
    "recommendation": null,
    "latency_ms": null,
    "dispatch_accuracy_pct": null,
    "reasoning_append": null
  }
}
```

## 5. Component Architecture

### 5.1 Kit side — `thermalsight_ooda/event_emitter.py` (new file)

Thin writer. Appends JSON lines to `results/events.jsonl`. Rotates on launch (timestamped backup, fresh file). Unit-testable without any Kit/Isaac dependency.

Public API:
```python
class EventEmitter:
    def __init__(self, log_path: Path): ...
    def emit(self, event_type: str, payload: dict) -> None: ...
    def close(self) -> None: ...
```

`DecideModule` receives an `EventEmitter` instance in its constructor (optional, `None`-safe for headless Docker tests). Hooks:
- `thermal_alert` on PATROL→INVESTIGATE.
- `phase_change` on every phase transition.
- `telemetry` every 25 physics steps.
- `agent_diagnostic` with `state="INITIATING_EVALUATION"` on INVESTIGATE start.

### 5.2 Bridge — `palantir_integration/event_service.py` (new file, ~80 lines)

FastAPI service. Single file. Runs in WSL2 alongside existing Docker workflow, or directly on Windows — both work because `results/events.jsonl` is on Windows disk accessible from both.

Endpoints:
- `GET /events/stream` — SSE endpoint. Tails `events.jsonl` with `aiofiles`. Emits each line as `data: <json>\n\n`.
- `GET /health` — returns `{"status": "ok", "log_exists": bool, "log_size_bytes": int}`.

Port: `8100`.

### 5.3 Frontend — `webapp/` (new directory)

React + TypeScript + Vite. Single-page app.

```
webapp/
├── package.json
├── vite.config.ts
├── index.html
├── src/
│   ├── main.tsx
│   ├── App.tsx
│   ├── hooks/
│   │   └── useEventStream.ts       # EventSource wrapper
│   ├── panels/
│   │   ├── DroneStatus.tsx
│   │   ├── SpatialTelemetry.tsx
│   │   ├── LiveTemperature.tsx
│   │   ├── SafetyHazardLog.tsx
│   │   ├── MissionClock.tsx
│   │   └── AgentDiagnostics.tsx
│   ├── theme/
│   │   └── tokens.ts                # Color palette constants
│   └── types/
│       └── events.ts                # TypeScript interfaces matching §4 schema
```

`useEventStream` hook signature:
```typescript
function useEventStream(url: string): {
  alerts: ThermalAlert[];
  telemetry: TelemetryEvent | null;
  phase: PhaseChangeEvent | null;
  agent: AgentDiagnosticEvent | null;
  connected: boolean;
};
```

Panels are pure presentational components receiving props. No per-panel state.

## 6. Phase Plan (12 hours, same format as your established sprint style)

### Phase 1 — Event emission + FastAPI bridge (3h)

**Objective:** `starlink_windows.py` writes structured events; FastAPI exposes them as SSE; both verified end-to-end with `curl`.

- **Step 1.1 (45m):** Create `thermalsight_ooda/event_emitter.py`. 4 unit tests in `tests/test_event_emitter.py` (init, emit, rotate, close). Ruff clean.
- **Step 1.2 (1h):** Wire `EventEmitter` into `DecideModule` constructor. Emit `thermal_alert` on PATROL→INVESTIGATE, `phase_change` on every transition, `telemetry` every 25 steps, `agent_diagnostic` on INVESTIGATE start. All four event types covered by 1 integration test.
- **Step 1.3 (45m):** Create `palantir_integration/event_service.py`. Two endpoints (`/events/stream`, `/health`). Uses `aiofiles` for async tail.
- **Step 1.4 (30m):** End-to-end smoke test. Launch `starlink_windows.py`, then in a second terminal: `curl http://localhost:8100/events/stream`. Watch events flow in real time around t=45s (rack_11 anomaly).

**Commit:** `"Day 7 Phase 1: event emitter + FastAPI SSE bridge — Pandora wire format"`

### Phase 2 — React dashboard + panels (3h)

**Objective:** Six panels render live data from the SSE stream.

- **Step 2.1 (30m):** Scaffold `webapp/` with Vite + React + TypeScript. Install `eventsource-parser` or use native `EventSource`. Single-page `App.tsx` with grid layout.
- **Step 2.2 (45m):** `useEventStream` hook. Subscribe to `/events/stream`. Dispatch events by type into state slots.
- **Step 2.3 (1h 15m):** Build 4 operator panels (Drone Status, Spatial Telemetry, Live Temperature, Safety Hazard Log). Bind to hook state. Use theme tokens. Render plain-English phase labels.
- **Step 2.4 (30m):** Engineering panel (Mission Clock). Full layout integration. Verify scroll behavior on Hazard Log (newest-first, cap at 50 entries).

**Commit:** `"Day 7 Phase 2: React dashboard — 5 panels consuming live SSE stream"`

### Phase 3 — Agent scaffold + polish (3h)

**Objective:** Agent Diagnostics panel ships with full v2 contract. Operator UX polished. Dashboard is visually complete.

- **Step 3.1 (45m):** AgentDiagnostics panel — five components (endpoint label, state pill, telemetry row, recommendation text, reasoning scratchpad). Four methods exposed via hook: `setState`, `setRecommendation`, `setTelemetry`, `appendReasoning`. Wire the `agent_diagnostic` event's `state` field to the state pill. Remaining methods are no-ops Day 7 (Day 8 wires them).
- **Step 3.2 (1h):** Apply color palette rigorously. State pills use functional tokens. Critical alerts use red `#C8102E`. Ambient lighting feel matches operator/safety aesthetic (not gamer-UI).
- **Step 3.3 (1h):** Plain-English translations everywhere. Phase names, aisle labels, severity chips. Responsive layout (dashboard usable at 1280px, great at 1920px). Hazard Log auto-scrolling + timestamp formatting.
- **Step 3.4 (15m):** Final ruff + pytest + commit.

**Commit:** `"Day 7 Phase 3: Agent diagnostics scaffold + operator UX polish (color palette, plain-English labels)"`

### Phase 4 — Smoke test + demo recording + docs (3h)

**Objective:** 5000-step run with complete anomaly cycle captured on video.

- **Step 4.1 (45m):** Cold-launch integration test. Checklist:
  1. Isaac Sim starts + scene loads.
  2. FastAPI starts + `/health` returns `ok`.
  3. React app loads in Chrome + "connected" indicator green.
  4. t=0-45s: telemetry updates every 0.5s, Drone Status = "Routine Scan."
  5. t=45s: first alert card appears in Hazard Log + state pill amber.
  6. t=45-60s: live temp red, phase = INVESTIGATE.
  7. t=60s: phase = RETURN, fallback logged if triggered.
  8. t=60-75s: phase cycle back to PATROL, alert clears.
  9. Subsequent cycles: 4-5 anomaly events total by t=5000 steps.
  10. Clean Ctrl+C → dashboard shows "disconnected" + final state preserved.
- **Step 4.2 (1h):** OBS recording. Dual-window capture: Isaac Sim left half (1920×1080 viewport), Chrome right half (1920×1080 dashboard). Lower-third terminal for console events. 3-5 minute narrated walkthrough:
  - Intro: "This is Project Starlink, a data center digital twin. The left window is the simulation runtime, the right is the operator-facing dashboard." (10s)
  - Setup: "Twelve server racks in three rows with two aisles. The drone is patrolling routine scan." (15s, show PATROL phase)
  - Anomaly: "At t=45 seconds rack 11 crosses 86 degrees Celsius — the critical threshold." (show live temp turning red, first alert card, state pill amber)
  - Response: "The drone enters INVESTIGATE phase, navigates to the hot rack, dwells 15 seconds." (show investigation, WaypointRouter cross-aisle transit)
  - Resolution: "Drone returns to patrol route; anomaly persists so the cycle repeats." (show 2-3 more cycles)
  - Architecture: "The dashboard is a React frontend reading from a FastAPI SSE bridge. Events use NVIDIA's Kit App Streaming wire format, so this will migrate to OVAS without a schema change in a future phase." (15s, terminal showing events.jsonl)
- **Step 4.3 (1h):** Write `docs/day7-pandora-hybrid.md` — architecture diagram (ASCII), event schema reference, rationale (cite the refs from Appendix A), known limitations, Day 8 migration path to full Kit App Streaming. Update README with Day 7 status and demo video link. *(V5.1 note: this step is dropped from the minimized Phase 4 scope; the architecture story moved to PROJECT_STARLINK_COMPLETE_V5_1.md and §8 of this spec.)*
- **Step 4.4 (15m):** Final commit.

**Commit:** `"Day 7 Phase 4: full OODA cycle demo recorded + documentation — Day 7 complete (Pandora-hybrid)"`

## 7. Agent Diagnostics Contract (Day 8 scaffold — unchanged from v2)

5 components, 4 methods. Day 7 wires only `setState` via the `agent_diagnostic` event. Remaining methods are no-ops Day 7 and wired Day 8.

Components:
- `agent.endpoint` → "NIM Endpoint: nvidia/nemotron-3-nano-30b-a3b"
- `agent.state` → pill: IDLE / INITIATING_EVALUATION / REASONING / RECOMMENDATION_READY
- `agent.telemetry` → "Latency: -- ms | Dispatch Acc: --%"
- `agent.recommendation` → "Awaiting thermal trigger…"
- `agent.reasoning` → collapsible scratchpad, ring-buffer last 50 lines, clear on new `ooda_cycle_id`

Methods (all exposed via hook, wired Day 8 except where noted):
- `setState(state: AgentState)` — wired Day 7 via `agent_diagnostic` event
- `setRecommendation(text: string)` — Day 8
- `setTelemetry(latencyMs: number, dispatchAccPct: number)` — Day 8
- `appendReasoning(line: string)` — Day 8

## 8. Known Limitations & Day 8 Kit App Streaming Migration

**What v3 ships:** Local-only. Two windows on one desktop. SSE transport. No authentication (localhost only).

**What v3 does NOT ship (Day 8 absorbs the in-browser viewport; multi-user / TLS / bi-directional control remain Day 12 stretch):**
- Bi-directional control (clicking a button in the dashboard does not send commands to Kit). Day 12 stretch.
- In-browser 3D viewport. Isaac Sim window provides the viewport natively in v3 — Day 8 brings the viewport into the React shell via Kit App Streaming.
- Multi-user streaming. Day 12 stretch.
- TLS / auth. Day 12 stretch.

**Day 8 migration to full Kit App Streaming:**

The Day 7 v3 architecture pre-committed the `{event_type, payload}` wire format specifically so the upgrade to NVIDIA's canonical Kit App Streaming pattern is a transport swap rather than a schema change. The reference implementation is the [`web-viewer-sample`](https://github.com/NVIDIA-Omniverse/web-viewer-sample) repository, validated at GTC San Jose March 2026 in the lab session "Develop AI-Powered Operational Dashboards for Digital Twin Applications" (instructors Ashley Goldstein and Justine Lin). The web client wires `OVAppStreamer` from `@nvidia/omniverse-webrtc-streaming-library` (v5.17.0, distributed via NVIDIA's private Artifactory rather than public npmjs — the `web-viewer-sample` repo includes the necessary `.npmrc` entry). The streamer is configured with `StreamType.DIRECT` and a `DirectConfig` object inside a `useLocalKit.ts` hook; that config object **must** be `useMemo`-wrapped, since otherwise every React re-render tears down and rebuilds the WebRTC connection.

The render service is a separate Kit container (`nvcr.io/nvidia/omniverse/usd-viewer:109.0.2`, 1.69 GB, NVIDIA Developer Program tier) running alongside Isaac Sim — not Isaac Sim itself. This split is forced by the Isaac Sim 5.1 release: the `omni.services.livestream.webrtc` extension that 4.x exposed for direct in-process browser streaming was removed in 5.1 (GitHub Discussion [`isaac-sim/IsaacSim#413`](https://github.com/isaac-sim/IsaacSim/discussions/413), confirmed by an NVIDIA maintainer). Consequently, Day 8's architecture has Isaac Sim continue to own physics + OODA + sensor sim + event emission, while the USD Viewer container owns the browser-reachable WebRTC viewport. A drone-transform bridge published from Isaac Sim and consumed by the Viewer keeps both processes rendering a synchronized scene from a shared USD stage.

A toolchain note caught during research: `web-viewer-sample` 1.5.2's `engines` field declares Node 18, but `@nvidia/omniverse-webrtc-streaming-library` requires Node 19+ (NVIDIA forum thread [358239](https://forums.developer.nvidia.com/t/358239)). Use Node 20 LTS to satisfy both — the `nvm install --lts` we already run for Vite is sufficient.

**Application code changes downstream of the hook: zero.** `EventEmitter.emit()` swaps to push through `omni.kit.livestream.messaging`'s `register_event_type_to_send()` + message-bus dispatch; the React side swaps `EventSource` for `OVAppStreamer`. Every panel — Drone Status, Spatial Telemetry, Live Temperature, Safety & Hazard Log, Mission Clock, Agent Diagnostics — keeps the same prop shape because the `{event_type, payload}` schema flows unchanged through both transports.

## 9. What Survives from v2

- `thermalsight_ooda/alerts.py` — the ThermalAlert dataclass. Preserved through the Day 7 v2 close-out. Used as the `thermal_alert` event payload in v3 verbatim.
- `tests/test_thermal_alert_schema.py` — 5 tests still passing, still relevant.
- Agent Diagnostics contract (§7) — unchanged from v2.
- Color palette — unchanged from v2.
- Dual-runtime pattern — Docker headless CI remains unchanged, Windows GUI is where Phase 4 demo records.

## 10. Out of Scope

- Modifying any code in `thermalsight_ooda/` beyond wiring `EventEmitter` into `DecideModule`.
- Touching the WaypointRouter, OODA phase logic, PID controller, thermal field, or any Day 1-6 code.
- Changing test logic or thresholds.
- Implementing Day 8 agent logic. Day 7 ships the diagnostic panel with only `setState` wired.
- Fixing MDL shader warnings on Windows (cosmetic, tracked in Day 6 known issues).

## Appendix A — References cited

Every recipe in this spec traces to one of:

**Local Isaac Sim 5.1.0 install (`C:\isaacsim\`):**

1. `C:\isaacsim\standalone_examples\api\isaacsim.simulation_app\livestream.py` — confirms stock Isaac Sim 5.1.0 Windows uses `omni.services.livestream.nvcf` (designed for the Isaac Sim WebRTC Streaming Client desktop app, not a browser). Justifies v3's SSE-bridge choice for local deployment.
2. `C:\isaacsim\extscache\omni.kit.livestream.messaging-1.1.1\omni\kit\livestream\messaging\scripts\extension.py` — source of the `{event_type, payload}` wire format v3 adopts.
3. `C:\isaacsim\extscache\omni.kit.livestream.messaging-1.1.1\omni\kit\livestream\messaging\tests\test_livestream_messaging.py` — worked example confirming the wire format.

**NVIDIA Omniverse Kit App Streaming (OVAS) documentation:**

4. OVAS Overview — https://docs.omniverse.nvidia.com/ovas/latest/index.html — confirms OVAS is a Kubernetes-driven platform for streaming Kit applications.
5. OVAS Requirements — https://docs.omniverse.nvidia.com/ovas/latest/deployments/infra/requirements.html — full Kubernetes + node-pool + GPU Operator + load balancer prerequisites cited in §2. Establishes why full OVAS deployment exceeds the 12-hour Day 7 budget.
6. OVAS Application Streaming API — https://docs.omniverse.nvidia.com/ovas/latest/api-docs/app_streaming-api_1.8.0.html — confirms the production OVAS API uses the same `{event_type, payload}` message structure as the local `omni.kit.livestream.messaging` extension. This is what makes the Day 8 migration path a transport-only swap.
7. NGC Omniverse Kit App Streaming Collection — https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/collections/kit-appstreaming-collection — confirms NVIDIA Developer Program access to OVAS containers (Containers: Applications and Profiles Service, AWS NLB Manager, Session Manager, Resource Management Control Plane, USD Viewer; Helm Charts: same five components).

**In-repo (preserved through v2 revert):**

8. `scripts/starlink_windows.py` — Day 6 launcher, integration point for `EventEmitter`.
9. `thermalsight_ooda/alerts.py` — `ThermalAlert` schema reused as `thermal_alert` event payload.
10. `thermalsight_ooda/waypoint_router.py` — `current_aisle()` used by Spatial Telemetry panel.
