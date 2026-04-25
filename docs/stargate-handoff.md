# Project Stargate — Handoff from Project Starlink

**Status:** Handoff document, written 2026-04-25. Stargate has not started.
**Author of this handoff:** Mel Torres + Claude Code (Starlink session, HEAD `258615d`).
**When to read this:** when you (or a future Claude Code session) are about
to start Project Stargate and need to know what to carry forward from
Starlink, what to leave behind, and how the two projects couple at runtime.

---

## 1. What Stargate is

Stargate is the project that takes the Kit App Streaming + WebRTC + LLM chat
work originally scoped as V5.1 Days 8-12 and ships it as a standalone
follow-on project. The CMU deliverable for Project Starlink ships at the
Day 7 black-panel dashboard with a two-window OBS capture; Stargate is the
"production story" upgrade — a single-pane Chrome dashboard with the
Omniverse Kit viewport embedded via WebRTC, plus bidirectional control
channels (utilization slider, monitoring toggle), modeled on NVIDIA's GTC
2026 reference pattern from the lab session "Develop AI-Powered
Operational Dashboards for Digital Twin Applications" (instructors Ashley
Goldstein and Justine Lin, March 2026).

**Stargate is NOT:**
- A fork of Starlink (no `git clone` of the Starlink repo).
- A rewrite (Starlink continues to run unchanged as the simulation source).
- A replacement for Starlink in the CMU paper (Starlink ships at Day 7;
  Stargate is the demo upgrade for Day 11+ if/when scoped back in).

**Stargate IS:**
- A NEW repo at `~/project/stargate/` (sibling to `~/project/starlink/`).
- A Kit app + React app + Docker infra that consumes Starlink's outputs.
- Coupled to Starlink at runtime via two JSONL files on disk (see § 3).

---

## 2. Why we are deferring from Starlink

Two empirical facts drove the deferral:

1. **Phase A (Kit container WebRTC negotiation) is the highest-risk step**
   in the migration. First-time WebRTC bring-up in a WSL2-hosted Docker
   environment with `--network=host` carries a documented 6+ hour debug
   tail in NVIDIA forum threads. The CMU deliverable timeline cannot
   absorb that risk.
2. **Isaac Sim 5.1 removed `omni.services.livestream.webrtc`** (GitHub
   Discussion `isaac-sim/IsaacSim#413`). The migration architecture
   therefore requires a *separate* Kit rendering container (the
   `nvcr.io/nvidia/omniverse/usd-viewer:109.0.2` image) sitting alongside
   Isaac Sim, with a drone-transform bridge between the two processes.
   This is more infrastructure than a typical "swap a hook" upgrade.

Stargate gets to invest the time properly. Starlink ships clean.

---

## 3. The coupling contract — how Stargate consumes Starlink

This is the keystone. Get this right and the rest is mechanical.

### 3.1 Wire format (already pre-committed in Starlink Phase 1)

Both projects share the schema `{ event_type: string, payload: object }`,
matching NVIDIA's `omni.kit.livestream.messaging-1.1.1` extension verbatim.
Starlink's four event types (`thermal_alert`, `phase_change`, `telemetry`,
`agent_diagnostic`) are unchanged. Stargate **adds** outbound event types
on the WebRTC data channel: `monitoring_toggle`, `utilization_change`, and
optionally `chat_query` if the LLM panel is in scope.

### 3.2 Filesystem coupling (the runtime contract)

| File | Producer | Consumer | Status |
|---|---|---|---|
| `~/project/starlink/results/events.jsonl` | Starlink `thermalsight_ooda/event_emitter.py` | Stargate's React app via FastAPI SSE (existing) OR via direct WebRTC data channel (Stargate Phase D) | **Already shipped in Starlink.** |
| `~/project/starlink/results/drone_transform.jsonl` | Starlink `OODABackend.update()` (NEW — small Starlink edit) | Stargate Kit container's `stargate.bridge` Python extension | **Does not exist yet — add in Stargate Phase C.** |

The `drone_transform.jsonl` write site in Starlink is the only intentional
Starlink modification Stargate will require. Schema:

```json
{"sim_time": 1.234, "position": [x, y, z], "orientation": [qx, qy, qz, qw]}
```

50 Hz cadence. Append-only. Rotates on Isaac Sim launch (mirrors the
existing events.jsonl rotation pattern).

### 3.3 Process topology

Three processes on two hosts:

```
Windows:
  - Isaac Sim 5.1 (Starlink unchanged)
  - usd-viewer Kit container (Stargate, Docker)

WSL host:
  - React + Vite dev server (Stargate)
  - [optional] FastAPI SSE bridge (Starlink) — kept if Stargate's Phase D
    is not yet shipped; redundant once data channel takes over events too
```

Chrome on Windows reaches Stargate's React app at `localhost:5173` via WSL
forwarding (same as Starlink Day 7).

---

## 4. What to replicate / edit / ignore from Starlink

### 4.1 Replicate (carry forward as-is)

Pure documents and conventions. Copy the *content*, not the files.

- **Wire format spec** — `docs/day7-dashboard-specs-v3.md` §4 + §8. The
  `{event_type, payload}` discipline plus the four existing event-type
  schemas. Copy verbatim into Stargate's Phase 1 spec.
- **Palette tokens** — `webapp/src/theme/tokens.ts` 8 colors. Stargate
  inherits them so the visual language stays consistent.
- **Hook pattern** — single `useEventStream`/`useLocalKit` hook owning all
  state via `useReducer`, prop-drilled to panels. No state-management
  library.
- **Operator-gate discipline** — phase-by-phase commit boundaries with
  explicit gate criteria, NEVER amending past commits, evidence-citation
  rule for any Kit/Isaac-Sim API call.
- **Determinism via `--seed 42`** — Stargate Kit container should accept a
  seed argument so demo recordings are reproducible.

### 4.2 Edit (carry forward but adapt)

Documents with structural value but Starlink-specific content.

- **`docs/architecture.md` Layer 2 section** — already specified for
  Stargate's architecture. Port verbatim into Stargate's `docs/architecture.md`.
- **`README.md` Dashboard startup section** — port the three-terminal
  pattern, add the `usd-viewer` container as a fourth terminal.
- **`PROJECT_STARLINK_COMPLETE_V5_1.md` Day 8 block** — becomes Stargate's
  Phase 1 spec. Lift the 4-phase plan (Kit container → React `OVAppStreamer`
  → drone-transform bridge → bidirectional data channel).
- **CLAUDE.md** — DO NOT copy. Write a fresh Stargate-scoped CLAUDE.md
  (~50-80 lines, Kit-app-focused). Cite Starlink's CLAUDE.md as the
  upstream simulation source.
- **`webapp/` structure** — port the directory layout and Vite config, but
  rebuild `App.tsx` around the `<SceneViewer>` panel with embedded
  WebRTC viewport instead of the existing six-panel grid. The six panels
  themselves can be lifted into Stargate as components, just rearranged.

### 4.3 Ignore (do NOT carry to Stargate)

OODA / simulation / Day 1-6 artifacts that live and die in Starlink.

- `thermalsight_ooda/` — entire OODA stack stays in Starlink.
- `scripts/starlink_standalone.py`, `scripts/starlink_windows.py` — Starlink
  launchers. Stargate has its own launchers (Kit + React + Docker compose).
- `palantir_integration/` — Stargate may add a similar bridge later, but
  start clean.
- `tests/test_ooda_*.py`, `tests/test_waypoint_router.py`, etc. — OODA
  tests, Starlink-specific.
- `docs/day7-retrospective.md`, `docs/day*-SUPERSEDED.md`, `docs/day5-*.md`,
  `docs/day6-*.md` — historical retrospectives, Starlink lifecycle.
- `deps/pegasus/` — Pegasus submodule, OODA-specific.
- `assets/datacenter/` — same NVIDIA Data Center Assets Pack should be
  copied to Stargate (or symlinked), not forked.
- `scenes/datacenter_v1*.usda` — Stargate's Kit container loads its own
  USD reference. The simplest path: have Stargate's Kit container
  reference the same USD file Starlink built (read-only mount).

---

## 5. Recommended Stargate repo structure

```
~/project/stargate/                 (WSL2 native ext4, NOT /mnt/c/)
├── CLAUDE.md                       # Stargate-scoped, ~50-80 lines
├── README.md                       # Quick start + 4-terminal run order
├── .gitignore
├── docker-compose.yml              # usd-viewer Kit container service
│
├── kit_app/                        # Omniverse Kit app authoring
│   ├── stargate-dashboard.kit      # Kit app manifest (loads datacenter USD)
│   ├── extensions/
│   │   └── stargate.bridge/        # Python ext: tails Starlink's
│   │       ├── extension.py        # drone_transform.jsonl, drives
│   │       └── extension.toml      # /World/drone0 transform; subscribes
│   │                               # to WebRTC data channel for outbound
│   │                               # events from React (slider, toggle)
│   └── README.md
│
├── webapp/                         # React + TS + Vite (Starlink-derived)
│   ├── package.json                # @nvidia/omniverse-webrtc-streaming-library v5.17.0
│   ├── .npmrc                      # NVIDIA Artifactory entry (template
│   │                               # from web-viewer-sample)
│   ├── vite.config.ts              # binds 0.0.0.0:5173
│   └── src/
│       ├── App.tsx                 # SceneViewer + Operator/Engineering panels
│       ├── hooks/
│       │   ├── useLocalKit.ts      # OVAppStreamer setup; useMemo MANDATORY
│       │   └── useDataChannel.ts   # bidirectional event handling
│       ├── streaming/
│       │   └── streamingEvents.ts  # sendUtilizationChange, sendMonitoringChange,
│       │                           # [optional] sendChatQuery
│       ├── panels/
│       │   ├── SceneViewer.tsx     # <OVAppStreamer> wrapper
│       │   ├── UtilizationSlider.tsx
│       │   ├── MonitoringToggle.tsx
│       │   ├── DroneStatus.tsx     # ported from Starlink
│       │   ├── LiveTemperature.tsx # ported from Starlink
│       │   ├── SpatialTelemetry.tsx# ported from Starlink
│       │   ├── SafetyHazardLog.tsx # ported from Starlink
│       │   ├── MissionClock.tsx    # ported from Starlink
│       │   └── AgentDiagnostics.tsx# ported from Starlink (or LLM chat)
│       ├── theme/tokens.ts         # 8 colors, ported from Starlink
│       ├── styles/global.css       # ported, panel-black baseline preserved
│       └── types/events.ts         # wire format types (extend Starlink's)
│
├── docs/
│   ├── architecture.md             # ported Starlink Layer 2 section
│   ├── starlink-coupling.md        # this handoff distilled
│   ├── kit-app-authoring.md        # how to author the .kit manifest
│   └── nvidia-artifactory-setup.md # how to get Artifactory access
│
└── tests/
    └── (mostly placeholder until Phase 4)
```

---

## 6. Phase plan (V5.1 Day 8 → Stargate Phase 1-4)

Lifted from the Explore + Plan output of Starlink session 2026-04-25.

| Phase | Objective | Time |
|---|---|---|
| **1 — Kit render service stand-up** | `usd-viewer:109.0.2` container loads the data-center USD; WebRTC negotiation verified on `:49100` signaling + UDP `:47998` media via desktop WebRTC client. **Highest risk.** Allow spill. | 4-6 h |
| **2 — React `OVAppStreamer` integration** | `useLocalKit.ts` with `useMemo`-wrapped `DirectConfig`; `<SceneViewer>` panel embeds the Kit viewport in the dashboard. | 2-3 h |
| **3 — Drone-transform bridge** | Starlink `OODABackend.update()` appends to `results/drone_transform.jsonl` at 50 Hz. Stargate Kit extension tails it and drives `/World/drone0`. ≤100 ms sim-to-viewport lag. | 3-4 h |
| **4 — Bidirectional data channel** | `streamingEvents.ts` with `sendMonitoringChange` + `sendUtilizationChange`. Kit extension subscribes to data channel, dispatches handlers per `event_type`. | 2-3 h |
| **5 — Optional: LLM chat panel** | NIM API + Nemotron Nano + 3 ReAct tools. **Deferred per V5.1 unless time.** | 4-6 h |
| **6 — Validation + demo** | End-to-end smoke; 3-5 min single-Chrome-window OBS recording; architecture SVG. | 2-3 h |

**Total without LLM chat:** 13-19 h. **With LLM chat:** 17-25 h.

**Spill-tolerance (V5.1-documented):** if Phase 1 doesn't negotiate WebRTC
by hour 6, fall back to JPEG-over-SSE viewport (`omni.kit.viewport.utility
.capture_viewport_to_file` at 10-15 fps served as `data:image/jpeg;base64,…`
through a FastAPI bridge). Loses interactivity (no Phase 4) but keeps the
single-pane demo story and ships deterministically by hour 8.

---

## 7. Recommended Claude Code kickoff prompt for Stargate

Paste this into a fresh Claude Code session in `~/project/stargate/` (which
will not exist yet — first action is `git init`).

> Project Stargate kickoff. We are starting a new project that consumes
> the existing Project Starlink (`~/project/starlink/`, HEAD `258615d` as
> of 2026-04-25) as a runtime dependency. The full handoff context is in
> `~/project/starlink/docs/stargate-handoff.md` — read that first, in its
> entirety, before doing anything else.
>
> Your first three actions:
>
> 1. **Read** `~/project/starlink/docs/stargate-handoff.md` end to end.
>    This document defines the coupling contract, the repo structure,
>    the phase plan, and what to copy/edit/ignore from Starlink.
>
> 2. **Read** `~/project/starlink/PROJECT_STARLINK_COMPLETE_V5_1.md`
>    Day 8 block (lines ~248-264 of that file). This is the authoritative
>    spec for what Stargate Phase 1-4 builds.
>
> 3. **Read** `~/project/starlink/docs/day7-dashboard-specs-v3.md` §4
>    (event schema), §8 (Day 8 KAS migration paragraph), and the Appendix
>    A reference list. These are the wire-format and citation discipline
>    you carry forward.
>
> Then state back, in your own words, before writing any code:
>
> - What the runtime coupling between Starlink and Stargate looks like
>   (the two JSONL files + the WebRTC data channel).
> - Why Phase 1 (Kit container WebRTC bring-up) is the highest-risk step
>   and what the spill-tolerance plan is.
> - The exact files you propose to create in Phase 1, and the gate
>   criteria you'll verify before committing.
>
> Wait for my approval of your state-back before writing code. Standard
> Starlink discipline applies: phase-isolated commits, explicit operator
> gates between phases, evidence-citation rule on any Kit/Isaac-Sim API
> call, NEVER amend past commits, NEVER guess Kit APIs without citing a
> working file in the local Isaac Sim or `usd-viewer` install.
>
> Authoritative master plan: `~/project/starlink/PROJECT_STARLINK_COMPLETE_V5_1.md`
> (read-only — Stargate does not edit V5.1).
>
> Stargate's own scoped governing doc lives at `~/project/stargate/CLAUDE.md`
> (does not exist yet — you will write it as part of Phase 1).

---

## 8. Bibliography of Starlink artifacts Stargate references

These paths are pinned as of Starlink HEAD `258615d` (Day 7 close).

### Spec / governance documents

- `PROJECT_STARLINK_COMPLETE_V5_1.md` — master plan, V5.1 changelog,
  Day 8 block authoritative for Stargate Phase 1.
- `CLAUDE.md` § Dashboard Architecture (Day 7 — Pandora-hybrid) — what's
  shipped today; the upstream simulation that Stargate consumes.
- `docs/day7-dashboard-specs-v3.md` — §4 event schema, §8 Day 8 KAS
  migration paragraph, Appendix A references.
- `docs/architecture.md` — Layer 1 (Day 7) and Layer 2 (Day 8 target).
  Layer 2 is essentially Stargate's blueprint.
- `docs/day7-retrospective.md` — DO NOT copy, but read once for context
  on why a native `omni.ui` extension approach was tried and abandoned.
  Stargate's "external React + WebRTC streamed viewport" architecture
  exists *because* of those four Kit 107.3 quirks.

### Code references

- `thermalsight_ooda/event_emitter.py` — Reference implementation of the
  JSONL event writer Stargate emulates for `drone_transform.jsonl`.
- `thermalsight_ooda/ooda_backend.py` — `OODABackend.update()` is the
  drone-transform write site Stargate Phase 3 will modify (NEW append at
  ~50 Hz; existing telemetry emit at 2 Hz unchanged).
- `palantir_integration/event_service.py` — Reference for rotation-aware
  tail. Stargate's Kit-side bridge needs the same inode + size-shrink
  detection if it tails files instead of taking a TCP socket.
- `webapp/src/hooks/useEventStream.ts` — Reference for the single-hook
  + `useReducer` pattern. Stargate's `useLocalKit.ts` is the same shape
  with an `OVAppStreamer` instead of `EventSource`.
- `webapp/src/theme/tokens.ts` — 8-color palette, port verbatim.
- `webapp/src/styles/global.css` — black-panel baseline + grid breakpoints,
  port verbatim.

### NVIDIA external references

- `web-viewer-sample` — https://github.com/NVIDIA-Omniverse/web-viewer-sample
  (canonical reference, includes the `.npmrc` template).
- `@nvidia/omniverse-webrtc-streaming-library` v5.17.0 — NVIDIA Artifactory
  (not public npmjs).
- `nvcr.io/nvidia/omniverse/usd-viewer:109.0.2` — 1.69 GB, NVIDIA Developer
  Program tier.
- GTC 2026 lab: "Develop AI-Powered Operational Dashboards for Digital Twin
  Applications" (Goldstein + Lin, March 2026).
- GitHub Discussion `isaac-sim/IsaacSim#413` — Isaac Sim 5.1 browser-streaming
  extension removal blocker.
- Forum thread `forums.developer.nvidia.com/t/358239` — Node 19+ requirement
  for the streaming library.

### What Starlink-the-running-system provides Stargate at runtime

- `~/project/starlink/results/events.jsonl` — live event stream while
  Isaac Sim is running.
- `~/project/starlink/results/drone_transform.jsonl` — NEW, after
  Stargate Phase 3 ships the small Starlink-side edit.
- `~/project/starlink/scenes/datacenter_v1_win.usda` — the same USD
  scene Stargate's Kit container loads (read-only mount or copy).
- `~/project/starlink/assets/datacenter/` — NVIDIA datacenter asset pack
  (244 MB, gitignored, copy or symlink to Stargate).
- `~/project/starlink/config/rack_layout.yaml` — rack positions, useful
  if Stargate's Kit extension needs to overlay rack labels in the viewport.

---

## 9. What this handoff document is NOT

- Not the Stargate Phase 1 spec. That gets written in `~/project/stargate/`
  as `docs/stargate-phase1-spec.md` analogous to Starlink's
  `day7-dashboard-specs-v3.md`.
- Not authoritative beyond Starlink HEAD `258615d`. If Starlink continues
  to ship after this date (e.g., Day 6 hardening passes, multi-drone, real
  Palantir), regenerate the relevant sections from current HEAD.
- Not a replacement for reading `PROJECT_STARLINK_COMPLETE_V5_1.md`. That
  master plan remains the truth-source for what Stargate is supposed to
  achieve.

---

## 10. Final note to future-Mel and future-Claude

The single most important thing this handoff captures is this: **the wire
format pre-commitment in Starlink Phase 1 was deliberate.** Every event
written to `events.jsonl` since Phase 1 has the shape NVIDIA's production
Kit App Streaming API expects. That decision turns Stargate from a
rewrite into a transport swap. Don't lose it.

Everything else is cleanup. The schema is the asset.
