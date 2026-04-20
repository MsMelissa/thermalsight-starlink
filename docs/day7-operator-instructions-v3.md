# Day 7 v3 — Operator Quick Guide

**Budget:** 6 hours today + 6 hours tomorrow.
**Goal:** A working dashboard that shows the drone doing its thing. Clean, honest, CMU-ready.

---

## Before You Start (5 minutes)

1. Close any running Isaac Sim or Docker containers from yesterday.
2. Open four terminal tabs. Give them short names you can find at a glance:
   - `isaacsim` — PowerShell (Windows)
   - `claude` — where you run Claude Code
   - `ubuntu-wsl2` — WSL2 Ubuntu
   - `chrome` — not a terminal, just Chrome with one tab

3. Confirm the repo is on the expected commit:
   ```bash
   cd ~/project/starlink
   git log -1 --oneline
   ```
   Should show `f13b24a Day 7 v2 close-out…` or later.

---

## Today — 6 Hours

### Session 1A — Paste the opening prompt (5 min)

In your `claude` tab:
```
claude -n
```
Then paste the **Opening Prompt** block from `day7-claude-instructions-v3.md`. Claude Code will read the spec, state back its understanding (5 questions), and propose a Phase 1 plan.

**Your job:** Read the state-back. If any answer is wrong, correct it. Approve Phase 1 if it matches the spec.

### Session 1B — Phase 1: events + bridge (3h total, including Claude Code time)

Claude Code builds:
- `thermalsight_ooda/event_emitter.py`
- Wires it into `DecideModule`
- Creates the FastAPI service

**Your checkpoints** (you'll run these yourself):

**Checkpoint 1** — after Claude Code says Phase 1 is done, confirm Ruff + pytest pass:
```bash
# In ubuntu-wsl2 tab, assuming Docker workflow
docker compose run --rm starlink bash -c "ruff check . && /isaac-sim/python.sh -m pytest tests/ -v"
```
Expect 86+ passing tests. If anything fails, tell Claude Code the exact failure and revert to last green.

**Checkpoint 2** — verify the bridge works end-to-end (on Windows):
```powershell
# Tab 1 (isaacsim): launch the sim
.\scripts\sync_to_windows.bat
C:\isaacsim\python.bat C:\starlink_win\scripts\starlink_windows.py
```
```powershell
# Tab 2: start FastAPI (open new PowerShell at the repo root)
cd C:\starlink_win
python -m uvicorn palantir_integration.event_service:app --port 8100 --reload
```
```powershell
# Tab 3: verify events flow
curl http://localhost:8100/health
# Expect: {"status":"ok", ...}

curl -N http://localhost:8100/events/stream
# Expect: "data: {...}" lines streaming. First telemetry events within 1s.
# Around t=45s simulation time: a thermal_alert event.
```

If all three work: Phase 1 is green. Tell Claude Code to commit.

### Session 1C — Phase 2: React dashboard (3h)

Claude Code scaffolds the frontend. Your job is mostly to keep the isaacsim + FastAPI running from Session 1B so Claude Code can test against live events.

**Your checkpoints:**

**Checkpoint 3** — when Claude Code says Phase 2 is done:
```powershell
cd C:\starlink_win\webapp
npm install
npm run dev
```
Open Chrome to `http://localhost:5173`. Expected:
- Dashboard renders with 5 panels (Agent Diagnostics arrives Phase 3).
- "Connected" indicator somewhere (Claude Code will design this).
- Telemetry values updating every ~0.5s.
- Around t=45s: alert card appears in the Safety Hazard Log, state pill changes.

If everything works: tell Claude Code to commit Phase 2. Today's 6 hours are done.

**Save before you close anything:** `git status` should be clean (everything committed). If anything is uncommitted, figure out what and commit before walking away.

---

## Tomorrow — 6 Hours

### Session 2A — Phase 3: agent scaffold + polish (3h)

This is visual polish + the Day 8 agent placeholder. Claude Code works; you review.

**Checkpoints:**

**Checkpoint 4** — color palette applied rigorously. Look for:
- Operator View: green `#76B900` for routine states, amber `#E8A317` for INVESTIGATE, red `#C8102E` for critical temperatures.
- No stray blues or grays that aren't in the palette.
- "Routine Scan" / "Checking Hotspot" / "Returning to Base" — not "PATROL" etc.
- Engineering Diagnostics section collapsed until you click it.

**Checkpoint 5** — at t=45s in a fresh run, the Agent Diagnostics state pill transitions from "IDLE" to "INITIATING_EVALUATION." That's the Day 8 wire point.

### Session 2B — Phase 4: smoke test + demo (3h)

The most important 3 hours of the two days. This produces your CMU artifact.

**Step 1 — Dry-run the 10-item smoke test** (see `day7-dashboard-specs-v3.md` §6 Phase 4 Step 4.1). Run it once end-to-end with NO recording. Make sure every item passes. If item 5 or 6 doesn't work, fix it now, not during recording.

**Step 2 — Set up OBS** (15 min):
- Scene 1: Isaac Sim window filling left half of a 3840×1080 canvas.
- Scene 1: Chrome window filling right half.
- Scene 1: Thin lower-third with terminal output scrolling (optional but looks professional).
- Audio: Microphone only. Mute desktop audio to avoid Windows notification sounds.
- Output: MP4, 1080p, 30fps, high bitrate.

**Step 3 — Record** (60 min realistic; takes are normal):
- Do 2-3 takes. First one is always rough.
- Follow the narration outline in spec §6 Phase 4 Step 4.2. You don't have to read it word-for-word but hit every beat.
- Keep it 3-5 minutes. Longer loses attention.
- If you fumble, just pause, restart the sentence, and edit later.

**Step 4 — Write `docs/day7-pandora-hybrid.md`** (45 min):
- ASCII architecture diagram.
- The references from spec Appendix A.
- Known limitations (localhost-only, no bi-directional, single operator).
- Day 12+ migration path.
- This is the doc CMU evaluators will read if they want to understand what you built.

**Step 5 — Final commit + README update** (15 min):
- README.md gets a "Day 7 — Operational Dashboard" section at the top with:
  - 1-paragraph description.
  - Link to the demo video.
  - Link to the spec and hybrid doc.
  - Color palette swatch (optional but nice).

**Step 6 — Done.** Update `PROJECT_STARLINK_COMPLETE_V4.md` or whichever master doc tracks Day 7 status. Commit.

---

## Rules for You Personally

**If Claude Code proposes something not in the spec or instructions:** stop it. Say "that's out of scope for Phase N per `day7-claude-instructions-v3.md`. Revisit after the phase commits." This is the single biggest risk to your timeline.

**If you're stuck for more than 30 minutes on any single thing:** paste the full situation into chat with me and we debug together. Do not burn 2 hours fighting one bug. That's what killed v2.

**If a Kit/Isaac-Sim API does something unexpected:** do not let Claude Code "try a workaround." Stop, screenshot, paste to chat, we verify the spec first.

**If you're on Phase 2 and Phase 1 isn't fully green:** go back to Phase 1. Do not build on a shaky foundation. This is also what killed v2.

---

## What Success Looks Like

At the end of tomorrow's 6 hours, you have:
- A 3-5 min demo video showing the simulation + dashboard working together.
- A clean commit history (4 commits, one per phase).
- 86+ tests still passing.
- A README that a CMU evaluator can read in 2 minutes and understand what you built.
- An architecture document they can read in 10 minutes if they want details.
- An honest, defensible pitch: "I built a data center digital twin with a PID + OODA control loop and an operator-facing dashboard. The dashboard uses NVIDIA's Kit App Streaming event-schema wire format so it can migrate to production OVAS without application-code changes. For the CMU deliverable it runs on a local FastAPI SSE bridge."

That's it. Don't over-scope. You got this.
