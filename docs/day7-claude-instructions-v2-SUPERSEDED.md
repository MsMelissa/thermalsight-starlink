> **⚠ SUPERSEDED — do not follow these instructions.**
>
> These instructions prepared Claude Code to build the `omni.ui` extension dashboard described in `day7-dashboard-specs-v2-SUPERSEDED.md`. That architecture was abandoned on 2026-04-20; see `docs/day7-retrospective.md` for why.
>
> Day 7 v3 instructions will replace this file. Preserved for retrospective only.
>
> ---

# Day 7 — Claude Code Instructions v2

## Operational Dashboard & Mock Alert System Sprint

**Audience:** Claude Code (primary), human operator (Mel) for Windows GUI validation.
**Governing document:** `CLAUDE.md` — the Explore → Plan → Code → Commit workflow is non-negotiable.
**Technical spec:** `docs/day7-dashboard-specs-v2.md` — Claude Code must read it in full before planning.
**Runtime:** Isaac Sim 5.1.0 on Windows (GUI). Docker headless is NOT exercised in this sprint.
**Time budget:** 5–7 hours, targeting ~6 hours across four phases. **Agent Diagnostics Panel scaffolding is required Day 7**, not deferrable — it is the Day 8 foundation.

---

## Part 1 — The Prompt to Claude Code

Paste the block below into Claude Code as the opening prompt of the Day 7 session. Do not edit it. Every clause is load-bearing.

---

> **Day 7 sprint start.** We are building the native `omni.ui` operational dashboard (`thermalsight_dashboard`) and the mock alert system that replaces the superseded FastAPI + httpx + Streamlit architecture.
>
> **Governing workflow:** Explore → Plan → Code → Commit, per `CLAUDE.md`. Do not skip steps. Do not auto-implement. Present plans for approval before writing code. Commit at every phase boundary.
>
> **Explore phase — read these files in full before you do anything else:**
>
> 1. `CLAUDE.md`
> 2. `docs/day7-dashboard-specs-v2.md` — the technical spec for this sprint.
> 3. `docs/day6-visual-physx-validation.md` — the geometry this build consumes.
> 4. `thermalsight_ooda/waypoint_router.py` — `current_aisle()` is the spatial-telemetry source of truth. Do not reimplement zone logic.
> 5. `thermalsight_ooda/ooda_backend.py` — the state machine. **Also: identify which thread the backend `update()` loop runs on** (main Kit thread vs. worker thread). This determines UI deferral.
> 6. `thermalsight_ooda/decide.py` — where the alert callback gets wired in.
> 7. `config/rack_layout.yaml`
> 8. `scripts/starlink_windows.py` — how the Windows GUI boots.
>
> If any file is missing, its public API differs from what the spec assumes, or `WaypointRouter.current_aisle` does not exist with a string-returning signature, **stop and report before planning**. Do not invent fallbacks.
>
> **Before planning, state back in your own words:**
>
> 1. Which axis separates the three rack rows, and which exact method you will call to classify the drone's zone.
> 2. Where in `decide.py` the anomaly confirmation occurs and how your alert hook will attach there without changing existing logic paths. Also: how you will enforce fire-once-per-cycle semantics keyed on `ooda_cycle_id`.
> 3. Which thread the OODA backend runs on (Case A: main Kit thread, or Case B: worker thread — see spec §6.4). State your evidence. This determines whether `DashboardWindow.on_thermal_alert` can mutate `omni.ui` directly or must queue for the next Kit update.
> 4. The `omni.ui` color encoding byte order and why you will use a `_rgb()` helper rather than hand-computed integer literals.
> 5. How `extension.py::on_shutdown` will release every subscription (the `KitUpdateBridge` update-stream subscription and the `AlertBus` subscription) so hot-reload in the Windows GUI does not leak callbacks or crash on the second reload.
> 6. How the extension will import `from thermalsight_ooda.alerts import ThermalAlert` without `sys.path` manipulation (spec §4.2, second `[[python.module]]` block).
>
> **Then produce the Phase 1 plan only.** Phases 2–4 will be planned sequentially, each after the prior phase commits cleanly and I approve the next plan.
>
> **Scope guards (Out of Scope):**
>
> - No FastAPI, httpx, uvicorn, Streamlit, or any HTTP layer. Any reference to these in the repo or docs is superseded architecture.
> - No Nemotron or NIM API calls. The Agent Diagnostics Panel is a Day 8 placeholder with a documented contract — scaffold it, do not activate it.
> - No real Palantir Foundry integration. That is Day 12.
> - No `omni.physx.subscribe_physics_step_events` for UI updates — use `omni.kit.app.get_update_event_stream()` (spec §6.1 explains why).
> - No `print()` in extension code — use `carb.log_info / warn / error`.
> - No changes to `WaypointRouter`, to PID constants, to thermal models, to rack geometry, or to `scripts/starlink_standalone.py`.
> - No `omni.ui` rendering unit tests — visual validation is manual in the Windows GUI.
> - No scope creep into the MDL shader warnings from Day 6.
>
> **Commit cadence:** one commit per phase, with the exact messages listed in the spec. Run `ruff format` and `ruff check` on touched code before each commit. Run the test suite once before the final Phase 4 commit. Target: 80 tests passing (77 + 3 new).
>
> Begin the Explore phase now. Surface the state-back answers and then wait for approval to plan Phase 1.

---

## Part 2 — Why This Prompt Is Shaped This Way

Claude Code performs best with:

- **Explicit reading lists.** "Read `CLAUDE.md`" is not enough. Naming files forces targeted tool use and surfaces missing-file errors early, at the Explore gate, not mid-implementation.
- **State-back questions before planning.** The six questions are the six places the V1 spec was wrong or ambiguous. Forcing Claude Code to answer them out loud surfaces misunderstandings at the cheapest possible point in the loop.
- **Phase-by-phase approval.** Larger plan horizons compound error. One phase at a time keeps corrections local.
- **Explicit "do not do X" lists.** These are more valuable than "do Y" lists for Claude Code because they prevent helpful-but-wrong expansions (adding `uvicorn`, writing rendering tests, scope-creeping into shader fixes, using `print()`).
- **Commit messages pre-specified.** Avoids bikeshedding; keeps git history clean and readable.
- **Named Omniverse footguns.** Kit color byte order, update-stream vs. physics-step, subscription lifecycle, `[[python.module]]` path resolution — all are real bugs that Claude Code would otherwise discover at runtime in the Windows GUI, where you pay the iteration cost, not Claude Code.

---

## Part 3 — Human-in-the-Loop Operational Guide

Claude Code cannot see the Windows GUI. You are the eyes. This section tells you what to do and what to report back at each phase boundary.

### 3.1 Pre-sprint setup — extension search path (Option B, the recommended path)

Because you will iterate on UI many times in Phases 2 and 3, `\\wsl$`-style hot-reload is too flaky to rely on (file-change events don't reliably cross the 9P boundary). Sync the extension to a Windows-native path so Autoload hot-reload works on every save.

**One-time Windows setup:**

1. Open Windows Isaac Sim 5.1.0. Menu: `Window > Extensions`.
2. Gear icon (top right of the Extensions panel) → **Extension Search Paths**.
3. `+` → add `C:\starlink_win\deps`.
4. Hamburger (☰) → **Refresh**.

**One-time WSL2 setup — set up a sync loop:**

Open a dedicated WSL2 terminal and leave this running for the duration of the sprint. It mirrors the extension folder from WSL2 to the Windows path every time a file changes:

```bash
# Install inotify-tools once if not present
sudo apt-get install -y inotify-tools rsync

# Sync loop — run in a dedicated terminal for the whole sprint
cd ~/project/starlink
rsync -a --delete deps/thermalsight_dashboard/ /mnt/c/starlink_win/deps/thermalsight_dashboard/
while inotifywait -qr -e modify,create,delete,move deps/thermalsight_dashboard/; do
  rsync -a --delete deps/thermalsight_dashboard/ /mnt/c/starlink_win/deps/thermalsight_dashboard/
done
```

Every time Claude Code saves a file, this loop copies the change to `C:\starlink_win\deps\thermalsight_dashboard\` within ~100 ms, and Isaac Sim's Autoload hot-reloads the extension. Reliable iteration.

**After Claude Code completes Phase 1 scaffolding:**

1. Extension Manager search bar: `thermalsight`.
2. Locate **ThermalSight Dashboard** under the Third Party tab.
3. Toggle **Enable**. Check **Autoload**.
4. Dashboard docks next to the Property panel. Drag to reposition if desired.

---

**Footnote — Option A (`\\wsl$` path, not recommended for Day 7):**

If the rsync loop is infeasible, you can add `\\wsl$\Ubuntu-22.04\home\<user>\project\starlink\deps` as the Extension Search Path directly. Known limitation: file-change events from WSL2 ext4 do not reliably cross the 9P boundary, so Autoload hot-reload may not trigger on edits. Workaround is to toggle the extension off and back on after each save — slow and interrupts Claude Code's iteration. Only use this if you cannot run the sync loop.

### 3.2 Phase 1 validation — "does the empty window appear?"

After Claude Code commits Phase 1:

1. Confirm the sync loop is running (or refresh extensions manually if using Option A).
2. Enable the extension in the Extension Manager. Check Autoload.
3. You should see an empty dashboard window dock next to the Property panel.
4. Open `Window > Script Editor`. Run `from thermalsight_ooda.alerts import ThermalAlert`. No ImportError means the `[[python.module]]` path resolution is correct.
5. Press Stop / Play once to confirm no tracebacks appear in `Window > Console`.
6. Report back: window appeared (Y/N), import resolved (Y/N), any console tracebacks (paste verbatim).

### 3.3 Phase 2 validation — "do the panels look right?"

After Claude Code commits Phase 2:

1. Extension hot-reloads on save (if Option B sync loop is running).
2. Walk the palette check:
   - Window background: deep teal `#002F3D`.
   - Panel backgrounds: the lighter elevated surface `#0E4555`.
   - AI Agent Diagnostics panel (inside the collapsed "Engineering Diagnostics" section): the only place NVIDIA green `#76B900` appears as a border.
3. Drone Status value should read `"Routine Scan"` in NVIDIA green when Claude Code has stubbed the state feed. If Claude Code added a dev-only state dropdown for Phase 2 validation, cycle it through PATROL / INVESTIGATE / RETURN and confirm:
   - PATROL → "Routine Scan", `#76B900`
   - INVESTIGATE → "Checking Hotspot", `#E8A317`
   - RETURN → "Returning to Base", `#1D6F85`
4. Expand the Engineering Diagnostics section. Confirm the agent panel shows all **five** components:
   - `NIM Endpoint: nvidia/nemotron-3-nano-30b-a3b`
   - `Status: IDLE`
   - `Latency: -- ms  |  Dispatch Acc: --%`
   - `Awaiting thermal trigger…`
   - `(collapsed) No reasoning yet` — the `agent.reasoning` collapsible scratchpad. Expand it to confirm it renders, then re-collapse.
5. Confirm a non-technical construction/safety worker reading only the top four panels (Operator View, with Diagnostics collapsed) could understand drone intent, location, and hazard state without technical knowledge.
6. Report back: palette correct (Y/N), all six panels present (Y/N), any visual bugs.

### 3.4 Phase 3 validation — "does telemetry update and do alerts fire?"

After Claude Code commits Phase 3:

1. Press Play. The drone should begin its patrol.
2. Watch the **Location** label. As the drone crosses **X-axis** boundaries, the value cycles through `Row A`, `Aisle A-B`, `Row B`, `Aisle B-C`, `Row C`, `Perimeter`. If the label seems stuck or flips on along-aisle motion (Y-axis), the axis logic is wrong — report immediately.
3. Wait for Rack_C3 to cross 85 °C (~30 s sim time).
4. Expected transition — all within one Kit update of DecideModule firing:
   - Drone Status label flips from `"Routine Scan"` (green) to `"Checking Hotspot"` (`#E8A317`).
   - Temperature panel jumps to `STATE_CRITICAL` red with a left-edge bar (no flashing — solid).
   - A critical alert card with thick red border, `⚠` glyph, and `CRITICAL HEAT HAZARD: Rack_C3` appears at the top of the Hazard Log.
   - Agent Diagnostics `Status:` flips from `IDLE` to `INITIATING EVALUATION`.
5. After INVESTIGATE completes, status flips to `"Returning to Base"` (`#1D6F85`).
6. Subscription-leak smoke test: Stop simulation. Disable the extension. Re-enable. No Console tracebacks. If re-enabling crashes Isaac Sim, the `on_shutdown` subscription release is broken — report immediately.
7. Report back with: screenshots of each state, any Console tracebacks (paste verbatim), whether the transitions happened inside a single Kit update.

If you see errors in the Console, copy them verbatim and paste them to Claude Code. Do not summarize — Claude Code needs the full stack.

### 3.5 Phase 4 validation — the full smoke test

Run the six-check table from spec §7. This is the rehearsal before the CMU demo recording. Each check must pass cleanly.

Record a screen capture of checks #2 → #5 → #6 uninterrupted. This is portfolio-grade material and must not include the dev dropdown (if Claude Code added one in Phase 2, it should have been removed before Phase 3 committed — verify before recording).

---

## Part 4 — Escalation Triggers

If any of these happen, stop and resolve before continuing:

| Trigger | Action |
|---|---|
| State-back answer #1 says "Y axis" | Stop. Claude Code has not read Day 6. Require re-read of `docs/day6-visual-physx-validation.md`. |
| State-back answer #3 skips the threading verification | Stop. Require explicit evidence (file + line number) before Phase 3 wiring. |
| State-back answer #5 is vague on subscription release | Stop. Require explicit `_sub = None` pattern documented before Phase 1 begins. |
| State-back answer #6 proposes `sys.path.insert` | Redirect to spec §4.2 — use the `[[python.module]]` block. `sys.path` hacks are out of scope. |
| Phase 2 plan proposes deferring any agent panel component (e.g., `agent.reasoning`) to "if time" or to Day 8 | Stop. Spec §5.7 requires all 5 components and all 4 public methods shipped Day 7. Days 8/9 are reserved for agent *logic*, not UI work. |
| Phase 2 plan omits any of the 4 public methods on `AgentDiagnosticsPanel` | Stop. The method signatures are the Day 8 handoff contract (spec §8). All four must be callable from the Kit script editor at Phase 2 commit. |
| Phase 1 plan proposes installing FastAPI / uvicorn / httpx | Stop. Spec explicitly forbids. V1 architecture is superseded. |
| Phase 1 plan uses `print()` instead of `carb.log_*` | Redirect. Omniverse idiom is `carb.log_info / warn / error`. |
| Phase 2 plan proposes writing `omni.ui` rendering unit tests | Redirect. UI is visual-validation only. Tests cover `AlertBus`, `ThermalAlert` schema, and `_rgb()`. |
| Phase 3 plan uses `omni.physx.subscribe_physics_step_events` for UI updates | Stop. Spec §6.1 requires `omni.kit.app.get_update_event_stream()`. Thread-safety is not negotiable. |
| Phase 3 proposes adding the extension to `sys.path` for Docker runs | Stop. Extension is Windows-GUI-only. Headless path must stay dashboard-agnostic. |
| Extension unload crashes Isaac Sim | Stop. `on_shutdown` subscription release is broken. Fix before Phase 4. |
| Alert fires multiple times per INVESTIGATE cycle | Stop. Hook should fire once per confirmation, keyed on `ooda_cycle_id`. |

---

## Part 5 — Post-Sprint Deliverables

- Four commits matching the messages in spec §12.
- Updated `PROJECT_STARLINK_COMPLETE_V4.md` — Day 7 entry reflecting what actually shipped + files-changed table.
- Screen recording of the smoke test (check #2 → #5 → #6).
- **Agent Diagnostics Panel acceptance proof:** from the Kit script editor, call each of the four public methods (`set_state`, `set_recommendation`, `set_telemetry`, `append_reasoning`) and confirm the panel updates visibly. Paste the four commands + screenshot into the retro as evidence the Day 8 handoff contract is live.
- Test count report: expected 80 (77 from Day 6 + 3 new: `test_alert_bus.py`, `test_thermal_alert_schema.py`, `test_style.py`).
- One-paragraph retro at the end noting: what took longer than the budget predicted, what assumptions in this spec turned out wrong, what Day 8 needs to know that this spec did not anticipate.

The retro is not optional. It's the feedback loop that makes the Day 8 spec better — and the fix for the kind of spec drift that caused the Y-vs-X axis bug in V1.
