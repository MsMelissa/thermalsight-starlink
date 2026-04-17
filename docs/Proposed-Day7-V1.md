CLAUDE CODE PROMPT: We are executing the Day 7 sprint: building the native omni.ui operational dashboard and mock alert system. I have created a detailed technical specification document for this 5-hour build. Please read docs/day7_dashboard_spec.md completely before taking any action. Once you have read it, outline your plan for Phase 1 and wait for my approval to begin coding.


# Day 7 Technical Specification: Operational Dashboard & Mock Alert System (.md file)

## Objective
Build a native `omni.ui` extension (`thermalsight_dashboard`) inside Isaac Sim 5.1.0 to serve as the operator-facing dashboard for the Stargate drone digital twin. This replaces the standalone Streamlit/FastAPI architecture with a native, zero-latency "Single Pane of Glass" inside the simulation viewport.

**Time Budget:** 5 Hours
**Target Audience for UI:** Non-technical construction and safety workers. Language must be plain English, and hazard warnings must be highly visible.

---

## Phase 1: Extension Scaffolding (0.5 Hours)
1. Generate an Isaac Sim extension in the workspace at `deps/thermalsight_dashboard`.
2. Configure `extension.toml` for Isaac Sim 5.1.0 compatibility.
3. Implement standard `omni.ext.IExt` lifecycle methods (`on_startup`, `on_shutdown`) to manage a dockable UI window.

---

## Phase 2: UI Layout & Terminology (1.5 Hours)
The UI must dock neatly near the main viewport. Build the layout using `omni.ui.VStack` and `omni.ui.HStack` with the following distinct components and *exact* terminology:

**1. Drone Status Panel**
* **Data Source:** `ooda_backend.py` state machine.
* **Translation Rules:**
    * If `PATROL` $\rightarrow$ Display **"Routine Scan"** (Color: Green)
    * If `INVESTIGATE` $\rightarrow$ Display **"Checking Hotspot"** (Color: Orange)
    * If `RETURN` $\rightarrow$ Display **"Returning to Base"** (Color: Blue)

**2. Spatial Telemetry (Aisle Tracking)**
* **Layout:** An `HStack` displaying the drone's current zone.
* **Format:** "Location: [Aisle/Zone Name]" (Font: Bold/Prominent).
* *Note: Logic for this is defined in Phase 3.*

**3. Live Temperature Metrics**
* **Format:** Large text readout in Celsius.
* **Color Rules:**
    * Below 85.0°C: Green or Standard White.
    * 85.0°C or higher: Flashing Red (or bright Red).

**4. Safety & Hazard Log (Mock Palantir Feed)**
* **Layout:** An `omni.ui.ScrollingFrame` stacking alert cards vertically.
* **Routine Entries:** Muted/Grey text (e.g., "Routine scan started").
* **Critical Alerts:** When an anomaly is confirmed, the new log entry MUST have a thick red border, a warning icon (⚠️), and bold red text (e.g., **"CRITICAL HEAT HAZARD: Rack C4"**).

---

## Phase 3: Event Wiring & Telemetry (2.0 Hours)
Bypass HTTP/network requests entirely. The simulation and UI share the Python 3.11 memory space.

**1. Aisle Location Tracking (Spatial Check)**
* Subscribe to the physics step event: `omni.physx.get_physx_interface().subscribe_physics_step_events`.
* Throttle the read (e.g., evaluate every 10-20 frames to save performance).
* Read the drone's absolute world Y-coordinate.
* Map the Y-coordinate to the bounding box geometry established in the Day 6 sprint (Rows A, B, C).
    * *Example:* `if y > min_bound and y < max_bound: ui_label.text = "Location: Aisle A-B"`

**2. The Mock Alert Trigger**
* Hook into the `DecideModule` of the OODA stack.
* When the drone is in `INVESTIGATE` and confirms the target rack exceeds the 85°C anomaly threshold, fire a local Python callback/event.
* **Payload:** `{"timestamp": current_time, "location": current_aisle_string, "rack_id": target_rack, "temp": actual_temp, "severity": "CRITICAL"}`.
* **Action:** The UI intercepts this payload and instantly appends a Critical Alert card to the Safety & Hazard Log `ScrollingFrame`.

---

## Phase 4: Validation
Once implemented, pause for human-in-the-loop validation. The user will run the Windows Isaac Sim GUI to verify:
1. The drone navigates the aisles correctly.
2. The Aisle Telemetry label updates dynamically as it passes Row A, B, and C.
3. The thermal materials glow based on the emissive ramp.
4. Upon detecting the anomaly, the UI shifts states to "Checking Hotspot" and the red critical hazard card appears in the log.

# **Human-in-the-Loop Operational Guide**
Here is your human-in-the-loop operational guide to support Claude Code during the 5-hour Day 7 sprint. Since your Docker GUI is blocked and you are relying on the Windows Isaac Sim viewport, you will need to map your WSL2 environment to your Windows interface to test the omni.ui dashboard as Claude builds it.

## **Pre-Sprint Setup: Mapping the Extension Path**

Because your project lives on the WSL2 native ext4 filesystem at ~/project/starlink, you must expose the new deps/thermalsight_dashboard folder to your Windows Isaac Sim GUI.

    - Once Claude Code completes Phase 1 (Extension Scaffolding), open your Windows Isaac Sim 5.1.0 GUI.

    - Navigate to Window > Extensions on the top menu bar to open the Extension Manager.

    - Click the Gear Icon (Settings) in the top right of the Extensions panel.

    - Under Extension Search Paths, click the green + button.

    - Add the Windows network path to your WSL2 project dependencies. Based on your system, this will look something like: \\wsl$\Ubuntu-22.04\home\melab\project\starlink\deps.

    - Click the Hamburger icon (☰) and select Refresh.

## **Supporting Phase 2: UI Construction**

Claude will write the omni.ui.VStack and omni.ui.HStack code, but you must enable the extension to view the dashboard mockup.

    - In the Extension Manager search bar, type thermalsight.

    - Locate the ThermalSight Dashboard under the Third Party tab.

    - Toggle the switch to Enable. You should see the dashboard dock into your viewport.

    **CRITICAL:** Click the small "Autoload" checkbox next to the extension. As Claude Code iterates and saves the extension.toml and Python files, Isaac Sim will hot-reload the UI automatically so you can verify the color-coding rules (e.g., Orange for "Checking Hotspot").

    Dock the new UI panel to the right or left of your main 3D viewport so it perfectly frames the drone camera feed for your final CMU demo video.

## **Supporting Phase 3: Event Wiring & Telemetry**

Claude will hook the spatial telemetry and OODA state triggers into the omni.physx step events. You need to provide real-time runtime feedback.

    The telemetry callbacks will only fire when the simulation is running. Press the Play button on the left toolbar (or hit Spacebar) to start the physics engine and begin the OODA loop.

    Open Window > Console to monitor the Python output.

    If Claude's boundary logic for the aisle tracking contains a typo or if the DecideModule fails to push the Mock Palantir payload, the errors will print here. Copy these exact error tracebacks from the Console and paste them to Claude Code so it can adjust its spatial mapping of Rows A, B, and C.

## **Phase 4: Human-in-the-Loop Validation (Smoke Test)**

This is the final rehearsal before recording the screen capture for your final project submission.

    Reset the Scene: Press Stop then Play to spawn the drone back at its initial Day 3 waypoint.

    Verify Telemetry: Watch the "Spatial Telemetry" UI label. Confirm it accurately shifts from "Location: Perimeter" to "Location: Aisle A-B" exactly as the drone crosses the physical threshold of the rows you fixed in Day 6.

    Verify Thermal Triggers: As the drone approaches the anomaly rack, ensure the 3D server rack material glows red based on the emissive ramp.

    Verify the Mock Alert: The moment the drone stops to hover (INVESTIGATE phase), check that the UI label turns flashing red and the "CRITICAL HEAT HAZARD" card drops into the Safety Log scrolling frame.

**_By handling the Isaac Sim visual validation directly on Windows, you let Claude Code focus entirely on the Python backend, keeping this build strictly within the 5-hour target._**