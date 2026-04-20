# Day 7 v3 — Claude Code Instructions

Read this alongside `docs/day7-dashboard-specs-v3.md` before starting. Paste the "Opening Prompt" section below into a fresh Claude Code session (`/clear` first).

---

## Opening Prompt (paste this into Claude Code after `/clear`)

```
We're starting Day 7 v3 — a clean re-architecture after v2's `omni.ui`
attempt was reverted. Current repo state: Day 6 baseline + preserved
ThermalAlert schema, HEAD = f13b24a, 82 tests passing.

READ FIRST, in order:
  1. CLAUDE.md — project identity and conventions
  2. docs/day7-dashboard-specs-v3.md — the full spec you'll implement
  3. docs/day7-retrospective.md — what v2 tried and why we pivoted
  4. thermalsight_ooda/alerts.py — the ThermalAlert contract we preserve

Do NOT read the SUPERSEDED v2 docs. They describe a different
architecture.

ARCHITECTURE SUMMARY (from spec §1-2):
- Isaac Sim renders the 3D viewport in its own window (unchanged).
- starlink_windows.py writes events to results/events.jsonl using the
  {event_type, payload} wire format from NVIDIA's Kit livestream
  messaging extension.
- A small FastAPI service (palantir_integration/event_service.py)
  tails that file and exposes Server-Sent Events on port 8100.
- A React/TypeScript dashboard in webapp/ subscribes to SSE and
  renders six panels.

Operator sees two windows side by side: Isaac Sim (left) + Chrome
dashboard (right). Demo video captures both.

BEFORE YOU PLAN, STATE BACK IN YOUR OWN WORDS:

1. Why we're writing to events.jsonl instead of emitting directly
   through the Kit livestream messaging extension — what's the
   trade-off, and what's the Day 12+ migration path?

2. The distinction between "Operator View" panels (Drone Status,
   Spatial Telemetry, Live Temperature, Safety Hazard Log) and
   "Engineering Diagnostics" (Mission Clock, Agent Diagnostics).
   Which audience does each serve?

3. Which existing files you will touch vs. leave alone. Explicitly
   confirm you will NOT modify anything in thermalsight_ooda/
   except DecideModule (for the EventEmitter wiring) and NOT touch
   the WaypointRouter, PID controller, thermal field, or phase
   transition logic.

4. The Day 8 agent scaffold contract — five components, four
   methods. Which method is wired in Day 7 and which are Day 8?

5. Any ambiguities you see in the spec that would block you from
   producing a concrete plan.

After you state these back, present your Phase 1 plan ONLY. Wait
for my approval before writing any code. Phase 2, 3, 4 plans come
after Phase 1 is committed.

Use the Explore → Plan → Code → Commit workflow from CLAUDE.md.
Phase gates are strict — one commit per phase per the spec.

Critical constraints:
- Budget: 12 hours (6 today, 6 tomorrow). Do not exceed scope.
- No file edits outside Phase N's declared file list.
- Every fix must cite a working reference (in-tree file or spec
  section). This is the lesson from the v2 retrospective.
- Ruff must be clean on every commit. Tests must pass.
- If a Kit/Isaac-Sim API behaves differently than the spec assumes,
  STOP and surface it. Do not guess-and-fix. Ask me.
```

---

## Phase Gates

Each phase is ONE commit with a specific message. Do not collapse phases together. Do not skip the commit boundaries.

### Phase 1 — Event emission + FastAPI bridge (3h)

**Files touched:**
- `thermalsight_ooda/event_emitter.py` (NEW)
- `tests/test_event_emitter.py` (NEW)
- `thermalsight_ooda/decide.py` (MODIFY — add `EventEmitter` parameter to `__init__`, emit at 4 hook points)
- `scripts/starlink_windows.py` (MODIFY — instantiate `EventEmitter`, pass to `DecideModule`)
- `palantir_integration/event_service.py` (NEW)
- `palantir_integration/requirements.txt` (NEW or MODIFY — add `fastapi`, `aiofiles`, `uvicorn[standard]`)

**Must NOT touch:** waypoint_router.py, ooda_backend.py (PID), thermal_field_node.py, orient.py, act.py, observe.py, any test file other than the new one, any Day 1-6 test.

**Gate criteria:**
- `ruff format .` and `ruff check .` clean.
- `/isaac-sim/python.sh -m pytest tests/` reports the expected count (82 Day 6 baseline + 4 new emitter tests = 86 minimum, plus any integration test added).
- Manual smoke test: launch `starlink_windows.py`, separately run `uvicorn palantir_integration.event_service:app --port 8100`, run `curl -N http://localhost:8100/events/stream` in a third terminal. Expect to see `data: {"event_type": ...}` lines streaming, with the t=45s anomaly producing a `thermal_alert`.
- `curl http://localhost:8100/health` returns `{"status": "ok", ...}`.

**Commit message (exact):** `Day 7 Phase 1: event emitter + FastAPI SSE bridge — Pandora wire format`

### Phase 2 — React dashboard + panels (3h)

**Files touched:**
- `webapp/` (NEW directory) — see spec §5.3 for full tree
- `.gitignore` (MODIFY — add `webapp/node_modules/`, `webapp/dist/`)
- `README.md` (MODIFY — add webapp startup instructions)

**Must NOT touch:** anything in `thermalsight_ooda/`, `scripts/`, or `tests/`. This phase is pure frontend.

**Gate criteria:**
- `cd webapp && npm install && npm run dev` launches Vite on port 5173.
- Chrome visits `http://localhost:5173` and the dashboard renders.
- With Isaac Sim + FastAPI both running, dashboard shows live telemetry updating.
- Hazard Log populates with a card at t=45s anomaly.
- No TypeScript errors in Vite output.

**Commit message (exact):** `Day 7 Phase 2: React dashboard — 5 panels consuming live SSE stream`

### Phase 3 — Agent diagnostics + UX polish (3h)

**Files touched:**
- `webapp/src/panels/AgentDiagnostics.tsx` (NEW)
- `webapp/src/hooks/useEventStream.ts` (MODIFY — add agent diagnostic handling)
- `webapp/src/theme/tokens.ts` (MODIFY if needed — ensure all 8 palette colors defined)
- `webapp/src/App.tsx` (MODIFY — integrate sixth panel, layout polish)
- Any panel file needing plain-English label additions

**Must NOT touch:** anything outside `webapp/`. No backend changes this phase.

**Gate criteria:**
- All six panels render.
- Agent Diagnostics state pill changes from "IDLE" to "INITIATING_EVALUATION" at t=45s anomaly.
- Color palette applied per spec §3 ("Color palette" block). No deviations, no added colors.
- Plain-English phase labels everywhere ("Routine Scan" not "PATROL") in the Operator View.
- Engineering Diagnostics section collapsed by default.

**Commit message (exact):** `Day 7 Phase 3: Agent diagnostics scaffold + operator UX polish (color palette, plain-English labels)`

### Phase 4 — Smoke test + demo + docs (3h)

**Files touched:**
- `docs/day7-pandora-hybrid.md` (NEW)
- `README.md` (MODIFY — Day 7 status + demo video link placeholder)
- NO code changes. This phase is test + document only.

**Gate criteria:**
- Full 5000-step cold launch completes without crash.
- All 10 smoke test checklist items from spec §6 Phase 4 Step 4.1 pass.
- Demo video recorded (OBS MP4, 3-5 min, saved to `results/day7-demo.mp4`).
- `docs/day7-pandora-hybrid.md` exists with architecture diagram + schema reference + Day 12 migration path.
- Final ruff + pytest clean.

**Commit message (exact):** `Day 7 Phase 4: full OODA cycle demo recorded + documentation — Day 7 complete (Pandora-hybrid)`

---

## Evidence-Citation Rule (non-negotiable)

This rule exists because the v2 retrospective traced every Kit quirk back to recipes written against generic docs. For every Kit/Isaac-Sim API call Claude Code makes, it must cite either:

1. A file in the local Isaac Sim install (`C:\isaacsim\` or `/mnt/c/isaacsim/` on WSL side) confirming the API exists and behaves as assumed, OR
2. A section in `docs/day7-dashboard-specs-v3.md` that traces the API to such a file.

If Claude Code wants to use an API that isn't cited anywhere in §2 or Appendix A of the spec, STOP and surface it. Do not "try and see." This is how v2 died.

**Exception:** Standard Python stdlib, FastAPI, React, TypeScript, aiofiles — these are well-documented, non-Kit libraries. Normal web-dev knowledge applies. The rule is specifically about Kit/Omniverse/Isaac-Sim APIs.

---

## Out-of-Scope (reject these requests if Claude Code proposes them)

- Browser WebRTC streaming of the Isaac Sim viewport. Spec §8 explains why — full OVAS deployment requires Kubernetes per the OVAS Requirements page cited in spec §2.
- Any `omni.ui` extension work. v2 tried that. Reverted.
- Bi-directional control (dashboard → Kit commands). Not needed for CMU deliverable. Future work.
- Multi-user streaming, TLS, authentication. Localhost-only is the v3 deployment target.
- Fixing the MDL shader warnings. Cosmetic, tracked in Day 6 known issues.
- Changing Day 1-6 code (PID, OODA logic, WaypointRouter, thermal field, PhysX, etc.).
- Implementing Day 8 agent logic. Day 7 ships the scaffold only.

---

## What to Do If Something Breaks

**"The messaging extension isn't enabling" / "omni.kit.livestream isn't found":** Don't fight it. We are NOT using that extension in v3 — we only matched its wire format. If you find yourself trying to enable it, re-read spec §2.

**"FastAPI tail of events.jsonl lags / drops events":** Acceptable for Phase 1 — we're local. If lag is >1s, consider switching from file-tail to an in-process `asyncio.Queue` that `EventEmitter` writes to and SSE reads from. But first: confirm it's really a problem by measuring.

**"React dashboard shows 'disconnected' after 60s":** Normal EventSource behavior. Confirm FastAPI sends SSE keepalives every 15s (`: keepalive\n\n` lines).

**"Phase 4 demo smoke test fails at step N":** STOP. Don't fix in place. Revert to last green commit, surface the failure to the operator.

If you hit a Kit/Isaac-Sim API issue you can't cite evidence for: STOP. Do not guess. Ask for operator input.
