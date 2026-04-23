# Project Starlink — Architecture

This document describes the system architecture as of Day 7 Phase 4 close
(commit `2ade4d3`) and the Day 8 Kit App Streaming migration target. It is
structured so an SVG diagram generator (another Claude chat, an LLM-backed
diagramming tool, or a human with Inkscape) can render the layouts directly
from the component / connection lists below without ambiguity.

---

## Layer 1 — What ships today (Day 7 Pandora-hybrid)

Three processes on two hosts. Chrome on Windows reaches both WSL services
via WSL2 localhost forwarding.

### Components (boxes for SVG)

| ID | Label | Host | File / module | Port | Notes |
|----|-------|------|---------------|------|-------|
| `B1` | Isaac Sim 5.1.0 | Windows (RTX 4090) | `scripts/starlink_windows.py` | — | Owns physics, OODA, sensors, thermal field |
| `B2` | OODABackend (Pegasus subclass) | inside `B1` | `thermalsight_ooda/ooda_backend.py` | — | PID + SO(3) attitude + phase state machine |
| `B3` | EventEmitter | inside `B1` | `thermalsight_ooda/event_emitter.py` | — | JSONL writer, rotates on launch |
| `B4` | events.jsonl | Windows disk | `C:\starlink_win\results\events.jsonl` (== `/mnt/c/starlink_win/results/events.jsonl` from WSL) | — | Append-only event log; rotates with timestamped backup |
| `B5` | FastAPI SSE bridge | WSL host (Ubuntu 22.04) | `palantir_integration/event_service.py` | `:8100` | Rotation-aware tail (inode + size-shrink for v9fs) |
| `B6` | Vite dev server | WSL host | `webapp/` (React 19 + TS) | `:5173` | Binds `0.0.0.0`; serves the React app |
| `B7` | React dashboard | Chrome on Windows | `webapp/src/App.tsx` | — | Six panels rendered |
| `B8` | useEventStream hook | inside `B7` | `webapp/src/hooks/useEventStream.ts` | — | Single `EventSource`, `useReducer`, prop-drilled |

### Panels rendered by `B7` (sub-boxes inside the dashboard)

| ID | Label | Section | Wire-format event consumed |
|----|-------|---------|----------------------------|
| `P1` | Drone Status | Operator View | `telemetry`, `phase_change` |
| `P2` | Live Temperature | Operator View | `telemetry` (`hot_rack`) |
| `P3` | Spatial Telemetry | Operator View | `telemetry` (`current_aisle`, `drone_position`) |
| `P4` | Safety & Hazard Log | Operator View | `thermal_alert` |
| `P5` | Mission Clock | Engineering Diagnostics (collapsible) | derived from all events |
| `P6` | Agent Diagnostics | Engineering Diagnostics (collapsible) | `agent_diagnostic` |

### Connections (arrows for SVG)

| From | To | Transport / Direction | Label |
|------|-----|-----------------------|-------|
| `B2` | `B3` | Python method call (in-process) | `EventEmitter` injected into `OODABackend.__init__` |
| `B3` | `B4` | File append (line-buffered) | `{event_type, payload}` JSONL |
| `B4` | `B5` | File tail via `aiofiles` | aiofiles + 1 Hz inode + size-shrink check |
| `B5` | `B8` | HTTP / Server-Sent Events | `GET /events/stream` (CORS allowlist: `:5173`) |
| `B6` | `B7` | HTTP | Vite serves `index.html` + bundle |
| `B8` | `P1`–`P6` | React props (single `useReducer`) | typed dispatch by `event_type` |

### Wire format (frozen)

All events on the wire share the shape `{ event_type: string, payload: object }`,
matching NVIDIA's `omni.kit.livestream.messaging-1.1.1` extension verbatim.
Four event types currently emitted by `B3`:

- `thermal_alert` — `ThermalAlert` dataclass (timestamp, location, rack_id, temperature_c, severity, drone_id, ooda_cycle_id)
- `phase_change` — from / to / reason / ooda_cycle_id
- `telemetry` — drone_position, current_aisle, hot_rack, ambient_f, phase (emitted at 2 Hz)
- `agent_diagnostic` — state (one of IDLE / INITIATING_EVALUATION / REASONING / RECOMMENDATION_READY)

### Suggested SVG layout

Three vertical swim-lanes (Windows | WSL | Chrome). Left swim-lane contains
`B1` with `B2` and `B3` nested inside, plus `B4` at the bottom of the lane
(disk). Middle lane contains `B5` and `B6` stacked. Right lane contains
`B7` with `B8` plus the six panels (P1–P6) in a 2×3 grid.

Arrows: `B3 → B4` (down), `B4 → B5` (right, label "tail"), `B5 → B8` (right,
label "SSE"), `B6 → B7` (right, label "Vite").

Color suggestion (informational, not normative): use the dashboard's own
palette tokens — `STRATEGIC_DEEP #002F3D` for body, `SLATE #1D6F85` for
component fill, `NVIDIA_GREEN #76B900` for "live" arrows, `RIGOR_GRAY #727171`
for component borders.

---

## Layer 2 — Day 8 target (Kit App Streaming migration)

The wire format is unchanged. Two things change: a new render service is added
alongside Isaac Sim, and the React side replaces `EventSource` with NVIDIA's
WebRTC streamer. Application code downstream of the hook does not change.

### New components

| ID | Label | Host | File / module / image | Port | Notes |
|----|-------|------|-----------------------|------|-------|
| `B9` | usd-viewer Kit container | Windows | `nvcr.io/nvidia/omniverse/usd-viewer:109.0.2` | `:49100` (signaling), UDP `:47998` (media) | Renders the USD scene; serves WebRTC browser stream |
| `B10` | drone-transform bridge | Windows | new module (Day 8 implementation) | — | Publishes `/World/drone0` pose from `B1` to `B9` (file-based or localhost socket) |
| `B11` | useLocalKit hook | inside `B7` | `webapp/src/hooks/useLocalKit.ts` (Day 8) | — | Wraps `OVAppStreamer` + `StreamType.DIRECT` + `DirectConfig`; **must `useMemo` the config** |

### Why a separate Kit container

Isaac Sim 5.1 removed the `omni.services.livestream.webrtc` extension that
4.x used for in-process browser streaming (GitHub Discussion
`isaac-sim/IsaacSim#413`). The remaining stock pathway,
`omni.services.livestream.nvcf`, targets the desktop WebRTC Streaming
Client app, not a browser. So Isaac Sim continues to own simulation while
the `usd-viewer` Kit container owns the browser-reachable WebRTC stream.

### Connections changed or added

| From | To | Transport / Direction | Label |
|------|-----|-----------------------|-------|
| `B1` | `B10` | Process → file or socket | drone-transform publish |
| `B10` | `B9` | Inverse — Kit reads | drone-transform consume; drives `/World/drone0` |
| `B9` | `B11` | WebRTC (signaling + media) | `OVAppStreamer` |
| `B11` | `B7` | React props | streamed viewport rendered as a panel inside `App.tsx` |

### Connections that stay (no change)

`B3 → B4 → B5 → B8` and `B8 → P1–P6` are all unchanged. The wire format
is unchanged. The six panels keep the same prop shape. This is the
"transport-only swap" the Phase 1 wire-format pre-commitment was designed
to enable.

### Suggested SVG layout for Layer 2

Same three swim-lanes; add a fourth box on the Windows side for `B9`
(usd-viewer Kit container) sitting next to `B1` (Isaac Sim). Add `B10`
(drone-transform bridge) as a small box bridging `B1` → `B9`. Inside the
Chrome lane, replace the `B7 ← SSE` arrow alone with two parallel arrows
into `B7`: one from `B5` (still SSE — events) and a new dotted-line
arrow from `B9` (WebRTC — viewport). Optionally render the SSE arrow
solid and the WebRTC arrow dotted to signal "Day 8 target, not yet shipped."

---

## Reference index

- **Spec:** `docs/day7-dashboard-specs-v3.md` (authoritative spec for the Day 7 ship; §8 describes the Day 8 KAS migration in detail)
- **Master plan:** `PROJECT_STARLINK_COMPLETE_V5_1.md` (overall sprint plan; Day 7 block + Day 8 block)
- **Living state:** `CLAUDE.md` § Dashboard Architecture (Day 7 — Pandora-hybrid)
- **Startup commands:** `README.md` § Dashboard (Day 7 — Pandora-hybrid)
- **NVIDIA reference:** [`web-viewer-sample`](https://github.com/NVIDIA-Omniverse/web-viewer-sample) (canonical Day 8 pattern); GTC 2026 lab "Develop AI-Powered Operational Dashboards for Digital Twin Applications" (Goldstein + Lin, March 2026)
- **Day 8 blocker citation:** GitHub Discussion [`isaac-sim/IsaacSim#413`](https://github.com/isaac-sim/IsaacSim/discussions/413) (browser-streaming extension removed in 5.1)

---

## Generation hint for SVG diagramming

Two diagrams, one per layer. Each diagram is roughly 1200×800 pixels.
Use rectangles for components (rounded corners ~6 px), arrows with arrowheads
for connections, and short text labels on each arrow naming the transport
(e.g., "JSONL", "SSE", "WebRTC"). Group the boxes inside swim-lanes
(Windows / WSL host / Chrome) and label each lane at the top. Keep the
two diagrams visually parallel so a reader can compare "today" and "Day 8"
side-by-side or stacked.
