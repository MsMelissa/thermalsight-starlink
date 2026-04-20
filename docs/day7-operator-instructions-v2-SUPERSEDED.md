> **⚠ SUPERSEDED — do not follow these instructions.**
>
> The operator playbook below was written for the `omni.ui` extension sprint (see `day7-dashboard-specs-v2-SUPERSEDED.md`). That architecture was abandoned on 2026-04-20 — Day 7 is pivoting to the NVIDIA GTC 2026 Pandora pattern (React + TypeScript + WebRTC). Day 7 v3 operator instructions will replace this file.
>
> See `docs/day7-retrospective.md` for the full context. Preserved here for retrospective only.
>
> ---

# Day 7 — Operator Instructions v2

## Mel's Playbook for the Dashboard & Mock Alert Sprint

**Your role:** Gatekeeper, headless-CI runner, visual validator. The only human who can see the Windows Isaac Sim GUI.
**Claude Code's role:** Writes the code, commits phase-by-phase, waits for your approval at each gate.
**Governing docs:**
- `docs/day7-dashboard-specs-v2.md` — the technical spec.
- `docs/day7-claude-instructions-v2.md` — Claude Code's prompt and workflow rules.
- **This document** — your operational playbook.

If the three docs ever appear to contradict: the spec wins for technical decisions, the Claude Code instructions win for workflow, this guide wins for your actions.

---

## Part 1 — Your Terminal Setup

Your Windows Terminal has four tabs today. Day 7 needs one more. Here is your working layout:

| Tab | Shell | Day 7 role |
|---|---|---|
| `claude` | WSL2 | Claude Code session — paste the prompt here |
| `ubuntu-wsl2` | WSL2 | Git, ad-hoc commands, reading files |
| `sync` (new — add this) | WSL2 | rsync + inotifywait loop pushing to Windows (blocking) |
| `docker` | Docker container shell (`root@c21e9ae3b556:/workspace/starlink`) | **Headless CI smoke test** after each phase (pytest + headless standalone) |
| `isaacsim` | PowerShell at `C:\isaacsim\` | Launching Windows Isaac Sim CLI runs (`python.bat scripts/starlink_windows.py`) if needed |

Add the `sync` tab: Windows Terminal dropdown → `New tab` → WSL2 profile → rename to `sync`. You'll paste the sync loop into it in §2.3.

### 1.1 The two-runtime validation pattern

Your Day 6 experience already taught you this: Docker catches the cheap bugs, Windows catches the GUI bugs. Day 7 preserves that sequence. At each phase gate:

1. **Docker first** (`docker` tab): pytest + a headless smoke script, if applicable. Fast, cheap, deterministic. If this fails, don't touch the Windows runtime yet.
2. **Windows second** (Isaac Sim GUI): visual validation, palette check, live OODA cycle confirmation. Expensive — consumes your full attention.

The dashboard extension itself is Windows-only (spec §3.5), so Phase 1–3 Docker tests are **test-suite only** for the dashboard. But `thermalsight_ooda/decide.py` gets modified in Phase 3 — that change must pass Docker headless before you touch Windows, because a broken `decide.py` breaks your Day 6 validation.

---

## Part 2 — Before You Start (25 min prep)

Complete every item below before you paste the Claude Code prompt.

### 2.1 Repo health check (`ubuntu-wsl2` tab)

```bash
cd ~/project/starlink
pwd                          # must be /home/melab/project/starlink
git status                   # working tree should be clean
git log --oneline -5         # confirm c1aa50e (Day 7 v2 docs) or later is at HEAD
ls -la docs/day7-*.md        # confirm three v2 docs present
```

If this operator guide is not yet committed alongside the other two, commit it before starting. Day 7 opens on a clean tree.

### 2.2 Confirm Day 6 baseline in Docker (`docker` tab)

You already have screenshot evidence of Day 6 passing, but it's worth one more clean run to confirm no drift since you moved the v2 docs:

```bash
# Inside the docker container
cd /workspace/starlink
/isaac-sim/python.sh -m pytest tests/ -v --tb=short 2>&1 | tail -20
```

Expected: 77 tests passing. If you see a different number, stop and reconcile before starting Day 7 — a Day 6 regression now will masquerade as a Day 7 bug later.

### 2.3 Start the sync loop (`sync` tab)

Paste into the `sync` tab and leave it running for the entire sprint:

```bash
cd ~/project/starlink

# First-time target setup
mkdir -p /mnt/c/starlink_win/deps
mkdir -p deps/thermalsight_dashboard

# Initial sync
rsync -a --delete deps/thermalsight_dashboard/ /mnt/c/starlink_win/deps/thermalsight_dashboard/ 2>/dev/null || true

# Watch loop — syncs on every file change within ~100ms
echo "[sync loop active — Ctrl+C to stop]"
while inotifywait -qr -e modify,create,delete,move deps/thermalsight_dashboard/ 2>/dev/null; do
  rsync -a --delete deps/thermalsight_dashboard/ /mnt/c/starlink_win/deps/thermalsight_dashboard/
  echo "[synced $(date +%H:%M:%S)]"
done
```

If `inotifywait` is missing: `sudo apt-get install -y inotify-tools rsync`. The loop sits idle until Claude Code creates the first file in Phase 1, then emits `[synced HH:MM:SS]` lines on every save.

### 2.4 Configure Windows Isaac Sim Extension Search Path (one-time)

Launch Windows Isaac Sim 5.1.0 from the Start menu. Then:

1. `Window > Extensions`.
2. Gear icon (top right) → **Extension Search Paths**.
3. `+` → add `C:\starlink_win\deps` → confirm.
4. Hamburger (☰) → **Refresh**. Extension won't appear yet — Phase 1 hasn't run.
5. Leave Isaac Sim running; minimize if desired.

### 2.5 Start your portfolio capture tool

Launch OBS or Xbox Game Bar, point capture at the Windows Isaac Sim window, record a 10-second throwaway to confirm it works. Test now, not at Phase 4.

### 2.6 Pre-flight checklist

Every box ticked before you paste the prompt into the `claude` tab:

- [ ] `sync` tab added, loop running
- [ ] Repo clean, correct branch, v2 docs present and committed
- [ ] Docker Day 6 regression test passed (77 tests)
- [ ] Windows Isaac Sim running with `C:\starlink_win\deps` as Extension Search Path
- [ ] OBS / Game Bar tested with throwaway recording
- [ ] Three v2 docs open for cross-reference
- [ ] Six focused hours committed (hydration, food, phone off)

---

## Part 3 — The Sprint Flow

Four phases, each ending at a gate. Each gate has **two sub-gates**: Docker passes, then Windows validates. You approve only after both sub-gates clear.

```
paste prompt (§4)
  ↓
Claude Code Explore phase
  ↓
state-back answers  ← Gate 0 (§4)
  ↓
Phase 1 plan presented  ← Gate 1a (approve plan)
  ↓
Phase 1 code + commit
  ↓
you run docker pytest  ← Gate 1b (tests pass)
  ↓
you validate in Windows Isaac Sim  ← Gate 1c (visual pass)
  ↓
Phase 2 plan presented  ← Gate 2a → code → 2b → 2c
  ↓
(same pattern through Phase 4)
  ↓
retro + Day 8 prep (§11)
```

You do not hand Claude Code blanket approval across multiple phases. Approvals are phase-scoped, and the Docker sub-gate runs before the Windows sub-gate every time.

---

## Part 4 — Gate 0: The State-Back Review

Highest-leverage gate in the sprint. Claude Code reads eight files and returns answers to six state-back questions from `day7-claude-instructions-v2.md` Part 1. Wrong answers here become Phase 3 bugs.

Rubric:

| # | Question topic | Correct signal | Red flag → your action |
|---|---|---|---|
| 1 | Which axis separates rows | "X axis" + names `WaypointRouter.current_aisle()` | "Y axis" → **stop**; re-read `docs/day6-visual-physx-validation.md` |
| 2 | Alert hook location | Specific function in `decide.py` + `ooda_cycle_id` fire-once guard | "Some callback" → push back, demand specifics |
| 3 | Threading model | Case A or Case B + file + line citation | "Probably Case A" → **stop**; evidence or nothing |
| 4 | Color byte order | "`0xAABBGGRR`" + `_rgb()` helper | Hand-computed integers → push back to spec §1.5 |
| 5 | Subscription release | Explicit `_sub = None` for both `KitUpdateBridge` and `AlertBus` | Vague → **stop**; require pattern |
| 6 | Importing `thermalsight_ooda` | Cites second `[[python.module]]` in `extension.toml` | `sys.path.insert` → push back to spec §4.2 |

**All six correct:**
> All six state-back answers are correct. Proceed to present the Phase 1 plan.

**Any wrong — be specific:**
> Answer #3 says "probably Case A." That's a guess. Re-read `thermalsight_ooda/ooda_backend.py` and cite the lines that show how `update()` is invoked. Do not proceed until you have evidence-based answers to all six.

Ten minutes here saves two hours in Phase 3.

---

## Part 5 — Phase 1: Scaffolding (~0.75 h)

### 5.1 Prep
Nothing new. Sync loop running, Isaac Sim waiting, docker tab ready.

### 5.2 Completion signal
Commit: `Day 7 Phase 1: thermalsight_dashboard extension scaffold + lifecycle`

### 5.3 Docker sub-gate (`docker` tab)

Phase 1 adds `thermalsight_ooda/alerts.py` (new dataclass) and the extension scaffold. Only the dataclass affects Docker:

```bash
cd /workspace/starlink
/isaac-sim/python.sh -m pytest tests/ -v --tb=short 2>&1 | tail -20
```

Expected: 77 + any new `test_thermal_alert_schema.py` or `test_style.py` tests Claude Code added = 78+. If tests fail, **stop** and have Claude Code fix before you touch Windows.

### 5.4 Windows sub-gate (Isaac Sim GUI)

1. Extension Manager → Hamburger → **Refresh**.
2. Search `thermalsight` → find under **Third Party**.
3. Enable. Check **Autoload**.
4. Dashboard window appears, docks next to Property panel.
5. `Window > Script Editor`:
   ```python
   from thermalsight_ooda.alerts import ThermalAlert
   print(ThermalAlert)
   ```
   No `ImportError` = `[[python.module]]` path resolution works.
6. Stop / Play once. Console clean.

### 5.5 Report back

> Phase 1 validation:
> - Docker tests: N passing (expected 78+)
> - Window appeared: Y/N
> - ThermalAlert import succeeded: Y/N
> - Console tracebacks: [paste or "none"]
>
> [If clean] Proceed to Phase 2 planning.

### 5.6 Time warning
Past 1.25h → stop. The bug compounds.

---

## Part 6 — Phase 2: UI Layout & Design System (~2.5 h)

### 6.1 Prep
Palette visible for eyeball reference:
- `#002F3D` — window background
- `#727171` — secondary text, borders
- `#76B900` — PATROL state + AI Agent border (only two places)
- `#E8A317` — INVESTIGATE
- `#1D6F85` — RETURN
- `#C8102E` — critical

### 6.2 Completion signal
Commit: `Day 7 Phase 2: dashboard panels + palette + Day 8 agent panel contract`

### 6.3 Docker sub-gate

Phase 2 is pure UI — no `thermalsight_ooda/` changes. But run tests anyway as regression insurance:

```bash
/isaac-sim/python.sh -m pytest tests/ -v --tb=short 2>&1 | tail -20
```

Expected: same count as end of Phase 1. Any decrease → **stop**, Claude Code silently modified something it shouldn't have.

### 6.4 Windows sub-gate — walk in this order

1. **Hot-reload sanity.** In `ubuntu-wsl2`: `touch deps/thermalsight_dashboard/thermalsight_dashboard/style.py`. Sync tab should emit a line; Isaac Sim reloads within 2s. If not, sync died — restart.

2. **Palette check.** Window is `#002F3D`. Panels are `#0E4555`. NVIDIA green (`#76B900`) appears in exactly two places: PATROL state value and AI Agent panel border.

3. **State translation check.** If Claude Code added a dev-only dropdown (allowed Phase 2, must be removed by Phase 3), cycle through:
   - PATROL → "Routine Scan" / `#76B900`
   - INVESTIGATE → "Checking Hotspot" / `#E8A317`
   - RETURN → "Returning to Base" / `#1D6F85`

4. **Operator audience check.** Collapse Engineering Diagnostics. Ask: "Could a non-technical construction or safety worker understand drone intent, location, and hazard state from just the visible panels?" If the answer needs the collapsed panel to be useful, the Operator View has failed its audience.

5. **Agent panel check — five components required.** Expand Engineering Diagnostics:
   - [ ] `NIM Endpoint: nvidia/nemotron-3-nano-30b-a3b`
   - [ ] `Status: IDLE`
   - [ ] `Latency: -- ms  |  Dispatch Acc: --%`
   - [ ] `Awaiting thermal trigger…`
   - [ ] `(collapsed) No reasoning yet` — expand the scratchpad, confirm it renders, re-collapse.

   Any missing → **stop**. Escalation trigger from Claude Code instructions §4 applies.

6. **Kit Script Editor method check.** All four public methods callable. Claude Code should have documented the access path to the panel instance. Example:
   ```python
   import thermalsight_dashboard
   ext = thermalsight_dashboard.get_window_for_validation()  # or whatever Claude exposes
   ext.agent_diagnostics.set_state("TEST REASONING")
   ext.agent_diagnostics.set_recommendation("Test recommendation text")
   ext.agent_diagnostics.set_telemetry(latency_ms=250, dispatch_acc_pct=92)
   ext.agent_diagnostics.append_reasoning("Observation: temp is 91C")
   ```
   Each should visibly update the panel. Screenshot as proof for the retro.

### 6.5 Report back

> Phase 2 validation:
> - Docker tests stable: Y/N
> - Hot-reload working: Y/N
> - Palette correct: Y/N
> - All 6 panels rendered: Y/N
> - All 5 agent components present: Y/N
> - All 4 agent methods callable: Y/N
> - Dev dropdown still visible: Y/N (must be removed before Phase 3)
> - Visual bugs: [paste]

### 6.6 Time warning
Past 3h → stop chasing layout. Have Claude Code make a focused fix pass; don't let Phase 2 consume Phase 3's budget.

---

## Part 7 — Phase 3: Event Wiring & Telemetry (~2.0 h)

### 7.1 Prep

This is the phase that modifies `thermalsight_ooda/decide.py`, which means Docker regression becomes **mandatory** at the sub-gate. Also: before Claude Code starts wiring, briefly press Play in Isaac Sim to confirm the Day 6 scene still loads and the drone flies. Rules out Day 6 regressions masquerading as Day 7 bugs.

### 7.2 Completion signal
Commit: `Day 7 Phase 3: Kit-update spatial telemetry + in-process alert bus + OODA hook`

### 7.3 Docker sub-gate (mandatory — decide.py changed)

```bash
cd /workspace/starlink
/isaac-sim/python.sh -m pytest tests/ -v --tb=short 2>&1 | tail -30
```

Expected: 80 passing (77 + 3 new). Any drop from Phase 2 → **stop**, do not touch Windows until fixed.

Additionally — run a short headless standalone to confirm `decide.py` still works end-to-end:

```bash
/isaac-sim/python.sh scripts/starlink_standalone.py --headless --num-steps 1000 2>&1 | tail -20
```

Look for: no tracebacks, drone Z stays in [1.18, 2.0], at least one INVESTIGATE cycle completes. If the Docker standalone broke, the import guard in §6.5 of the spec is probably wrong.

### 7.4 Windows sub-gate

1. **Dev dropdown removed?** If the Phase 2 dropdown is still there, commit hygiene violation. Require removal.

2. **X-axis telemetry test.** Press Play. Watch the Location label. As drone crosses **X**-axis boundaries, label cycles `Row A → Aisle A-B → Row B → Aisle B-C → Row C → Perimeter`. If it flips on Y-axis (along-aisle) motion, axis logic is wrong — **stop**, this is the V1 bug returning.

3. **Full OODA cycle.** Wait for Rack_C3 to cross 85°C (~30s sim time). Within one Kit update of the threshold:
   - [ ] Drone Status: "Routine Scan" → "Checking Hotspot" (`#E8A317`)
   - [ ] Temp panel: nominal white → `#C8102E` red + solid 2px left-edge bar (not flashing)
   - [ ] Hazard Log: new critical card at top, thick red border, `⚠`, `CRITICAL HEAT HAZARD: Rack_C3`
   - [ ] Agent `Status:` → `INITIATING EVALUATION`

4. **RETURN transition.** After INVESTIGATE completes, status → "Returning to Base" / `#1D6F85`.

5. **Subscription leak test — the one most likely to catch real bugs.** While simulation is playing:
   - Disable the extension. Re-enable. No tracebacks.
   - Disable again. Stop simulation. Re-enable. Still clean.
   - Repeat three times.

   Any crash or traceback → **stop**, `on_shutdown` is leaking subscriptions.

6. **Fire-once-per-cycle check.** Let simulation run through multiple INVESTIGATE cycles. Exactly one alert card per cycle, not one per frame. Duplicates → cycle guard missing.

7. **Emergency fallback still works.** Your Day 6 screenshot showed fallback firing at t=95s in the Windows run. In a long Phase 3 run, confirm that if/when the fallback fires, the dashboard still correctly reflects the drone's state transitions. The fallback is a RETURN-path feature and should show up as "Returning to Base" in the UI.

### 7.5 Report back

> Phase 3 validation:
> - Docker pytest: N passing
> - Docker headless standalone: clean / tracebacks [paste]
> - Dev dropdown removed: Y/N
> - X-axis telemetry correct: Y/N
> - Full OODA cycle transitions within one Kit update: Y/N
> - Subscription leak test clean over 3 cycles: Y/N
> - Fire-once-per-cycle: Y/N
> - Fallback integration: Y/N
> - Tracebacks: [paste or "none"]

---

## Part 8 — Phase 4: Validation & Portfolio Capture (~0.75 h)

### 8.1 Prep
Start OBS / Game Bar. Clear desktop notifications. Close email and Slack. Dock the dashboard exactly where you want it for the recording.

### 8.2 Completion signal
Commit: `Day 7 Phase 4: dashboard validated in Windows GUI — full OODA cycle demo`

### 8.3 Docker final run

```bash
cd /workspace/starlink
/isaac-sim/python.sh -m pytest tests/ -v --tb=short 2>&1 | tee /tmp/day7_final_pytest.log
```

Expected: 80 passing. Save the log for the retro.

### 8.4 Windows full smoke test

Run spec §7's six-check table. Every check passes.

### 8.5 Portfolio capture — two takes for safety

Take 1:
- Start recording. Press Play.
- Let the full cycle run: PATROL → INVESTIGATE (with alert card appearing, temp panel going red, agent status flipping) → RETURN → back to PATROL.
- Pan briefly to show Engineering Diagnostics expanded with `INITIATING EVALUATION` visible.
- Stop recording. Review playback immediately — audio levels, framing, clarity.

Take 2:
- Same flow. This is your backup.

### 8.6 Minimum portfolio artifacts

- [ ] Full OODA cycle recording (60–120s) × 2 takes
- [ ] Screenshot of each OODA state with dashboard visible (3 states × 1 = 3 screenshots minimum)
- [ ] Screenshot of Engineering Diagnostics expanded during an active alert
- [ ] Screenshot of Kit Script Editor showing all 4 agent methods callable (from Phase 2)
- [ ] Screenshot of Docker pytest final run (80 passing)

---

## Part 9 — Troubleshooting Quick Reference

| Symptom | Likely cause | Fix |
|---|---|---|
| Extension doesn't appear in Extension Manager | Sync loop died | Check `sync` tab still emitting lines; restart loop |
| Hot-reload not firing on save | Sync loop died or Autoload unchecked | Restart loop; verify Autoload checkbox |
| Console full of MDL shader warnings | Day 6 cosmetic issue | Ignore — not Day 7 scope |
| `from thermalsight_ooda.alerts import ThermalAlert` fails | `[[python.module]]` path wrong | Escalate to Claude Code — spec §4.2 |
| Temp label flashes | Claude Code over-implemented | Spec §5.4 requires solid, not flashing — push back |
| Multiple alert cards per INVESTIGATE | Fire-once-per-cycle guard missing | Escalation trigger in Claude Code instructions §4 |
| Isaac Sim crashes on second extension reload | `on_shutdown` leaking subs | Escalation trigger — stop, fix before continuing |
| Spatial telemetry stuck on "Unknown" | `current_aisle()` raised; check Console | Look for `[ThermalSight] current_aisle raised` warning |
| All panels wrong color | `_rgb()` byte-order bug | `test_style.py` should have caught this — rerun |
| Dev dropdown visible in Phase 3 | Commit hygiene violation | Require removal before Phase 3 approval |
| Docker pytest drops tests | Claude Code modified code silently | **Stop**, diff the commit, require reversion |
| Docker standalone crashes after Phase 3 | Import guard in `decide.py` wrong (spec §6.5) | Check that the `try/except ImportError` fallback is present |

---

## Part 10 — Your-Side Escalation Triggers

Independent of what Claude Code is doing, you stop the sprint when:

- **4.5 hours in, still in Phase 2.** The budget is 6h targeting ~5 at minimum. Past 4.5h in Phase 2 means Phase 3 + 4 will consume the remaining 2.5h, which is not enough. Descope or stop.
- **Two consecutive phase validations find the same bug.** Claude Code is not learning from corrections. Pause, diagnose the communication failure.
- **Docker tests drop even once.** The headless sub-gate is your early warning system. If it fails twice in a single phase, something is structurally wrong with the plan.
- **You're fatigued.** Past hour 5, your visual validation judgment degrades — colors start looking "close enough," subtle bugs slip past. Take a 15-minute break or call the sprint at a clean phase boundary.
- **Isaac Sim crashes twice in a row during Windows validation.** Do not push through. Capture the Console output, report, let Claude Code diagnose before continuing.

---

## Part 11 — Post-Sprint: Retro + Day 8 Prep

### 11.1 Write the retro (target: one page)

Required content:
- What took longer than budget predicted, and why.
- Assumptions in `day7-dashboard-specs-v2.md` that turned out wrong.
- Bugs caught at which sub-gate (Docker vs. Windows). This calibrates future gates.
- What Day 8 needs to know that this spec didn't anticipate.

### 11.2 Create `docs/day8-prep-notes.md` — carry-forward flags

These are decisions that must be made before Day 8 starts. Create the file and commit it:

```bash
cat > docs/day8-prep-notes.md <<'EOF'
# Day 8 Prep — Carry-Forward Decisions from Day 7

## 1. `agent.reasoning` scratchpad scroll/truncation policy

Day 7 ships the `append_reasoning(line)` method and the collapsible scratchpad
widget, but does NOT decide:

- Does the scratchpad show the full ReAct history for the current alert cycle,
  or the last N lines (ring buffer)?
- On new INVESTIGATE cycle, does the scratchpad clear, or does it accumulate
  across cycles with a separator?
- Is there an operator-facing "clear" button, or only a programmatic reset?

Day 8 must decide this before wiring the NIM client. The ReAct loop will emit
Observation/Thought/Action traces at unknown verbosity; choosing a policy now
prevents the scratchpad from growing unbounded and consuming the panel.

Recommendation: ring-buffer the last 50 lines, clear on new `ooda_cycle_id`,
no UI clear button (programmatic only).

## 2. NIM API latency budget

The `set_telemetry(latency_ms, ...)` method renders the latency value, but
Day 7 does not define what counts as "latency." Is it:

- Time from `invoke()` call to first token?
- Time from call to final tool-call resolution?
- Time from call to ReAct loop termination?

Day 8 must pick one and document it. Suggestion: total wall-clock from alert
publish to agent final answer — this is what an operator actually experiences.

## 3. Evaluation accuracy counter

`set_telemetry(..., dispatch_acc_pct)` implies a rolling accuracy metric.
Day 7 does not define:

- Rolling window size (last 10 decisions? session?).
- What counts as "correct" — is there ground truth in `config/thermal_scenarios.yaml`?
- Does the counter persist across sim restarts, or reset each session?

Day 10 evaluation harness will formalize this. Day 8 must make at least a
placeholder decision so the dashboard number means something.

## 4. Threading model re-verification

Day 7 selected Case [A/B] based on evidence at commit [hash]. If Day 8
introduces any async NIM client (likely — the OpenAI-style SDK is async by
default), re-verify the deferral pattern still holds. An async client
callback will NOT be on the main Kit thread.
EOF

git add docs/day8-prep-notes.md
git commit -m "docs: Day 8 prep — carry-forward decisions from Day 7 retro"
```

Fill in the bracketed values (`[A/B]`, `[hash]`) after Day 7 closes. Claude Code will read this file during the Day 8 Explore phase — that's how the flag gets reprised.

### 11.3 Update `PROJECT_STARLINK_COMPLETE_V4.md`

Day 7 entry should reflect what actually shipped. Files-changed table with one-line descriptions. Any deviations from spec §10 "Files to Create / Modify" — note them.

### 11.4 Celebrate briefly, then stop.

You'll be tempted to start Day 8 tonight. Don't. Sleep on it. Day 8 is agent logic — fresh judgment matters more than momentum.
