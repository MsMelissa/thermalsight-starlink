# Project Starlink — Day 1 Setup Guide

## What You Need

- **Machine:** Windows 11 + RTX 4090 (NVIDIA Driver 581.95+)
- **WSL2:** Ubuntu 22.04 (NOT Windows-native)
- **Docker:** Docker Engine in WSL2 (NOT Docker Desktop)
- **GPU passthrough:** nvidia-container-toolkit

---

## IMPORTANT: Filesystem Layout

**All development happens on the WSL2 native ext4 filesystem, NOT on `/mnt/c/`.**

The Windows filesystem mounted at `/mnt/c/` in WSL2 uses the 9P protocol to
bridge every I/O call across the VM boundary. This causes **3-10x slower file
operations** (up to 21x for small-file workloads like git and Docker). Docker
volume mounts from `/mnt/c/` are 4-5x slower than native ext4.

### Directory Strategy

| Path | Purpose | Speed |
|------|---------|-------|
| `~/project/starlink` (WSL2 native) | All source code, Docker builds, Isaac Sim runtime | Fast (native ext4) |
| `/mnt/c/Users/mel-x/...` | Avoid for development — use only if you need to copy a final artifact to Windows | Slow (9P over Hyper-V) |

### How to Access WSL2 Files from Windows

- **File Explorer:** `\\wsl$\Ubuntu-22.04\home\mel-x\project\starlink`
- **VS Code:** Use the **Remote - WSL** extension (run `code .` from WSL2 terminal)
- **Claude Code:** Run from your WSL2 terminal — it operates natively on the Linux filesystem

### Step 0: Migrate Repo to WSL2 Native Filesystem

If you currently have the repo on the Windows filesystem, migrate it:

```bash
# Inside WSL2 terminal:
mkdir -p ~/project
cp -r /mnt/c/Users/mel-x/project/starlink ~/project/starlink
cd ~/project/starlink

# Verify git history came along:
git log --oneline -3

# From now on, all work happens here:
# ~/project/starlink (NOT /mnt/c/Users/mel-x/project/starlink)
```

> **Why not `git clone` instead of `cp -r`?** You don't have a remote yet.
> Once you push to a GitHub remote, you can clone fresh into WSL2 instead.

---

## Session A: Docker + Isaac Sim (2h)

### Step 1: WSL2 + Docker Engine Setup

Open PowerShell as Admin:
```powershell
# Verify WSL2 is installed and running Ubuntu 22.04
wsl --list --verbose
# Should show Ubuntu-22.04 running under WSL2
```

Inside WSL2 (`wsl` from PowerShell):
```bash
# Install Docker Engine (NOT Docker Desktop)
# Follow: https://docs.docker.com/engine/install/ubuntu/

# Install nvidia-container-toolkit for GPU passthrough
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | \
  sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list | \
  sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
  sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
sudo apt-get update
sudo apt-get install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker

# Verify GPU is visible inside Docker
docker run --rm --runtime=nvidia nvidia/cuda:12.4.0-base-ubuntu22.04 nvidia-smi
```

### Step 2: Pull Isaac Sim Container

```bash
# Login to NGC (create free account at ngc.nvidia.com)
docker login nvcr.io
# Username: $oauthtoken
# Password: <your NGC API key>

# Pull Isaac Sim 5.1.0 (this is ~15GB, takes a while)
docker pull nvcr.io/nvidia/isaac-sim:5.1.0
```

### Step 3: Build Project Container

```bash
# Navigate to project on WSL2 native filesystem
cd ~/project/starlink

# Build the Starlink container (adds ROS 2 + Python deps on top of Isaac Sim)
docker compose build
```

### Step 4: Verify Isaac Sim Runs

```bash
# Start interactive shell in the container
docker compose run starlink

# Inside the container:
python -c "from isaacsim import SimulationApp; print('Isaac Sim OK')"

# Run full environment validation
python scripts/validate_environment.py
```

**Expected output:** Python 3.11 PASS, NVIDIA GPU PASS, Isaac Sim PASS (others may fail until Pegasus installed)

---

## Session B: Pegasus v5.1.0 Setup (2h)

### Step 5: Add Pegasus Submodule

From WSL2 host (not inside Docker — you need git credentials):
```bash
cd ~/project/starlink
git submodule add https://github.com/PegasusSimulator/PegasusSimulator.git deps/pegasus
cd deps/pegasus
git checkout v5.1.0
cd ../..
git add .gitmodules deps/pegasus
git commit -m "Add Pegasus v5.1.0 submodule"
```

Alternatively, run the setup script inside the Docker container:
```bash
docker compose run starlink
bash scripts/setup_pegasus.sh
```

### Step 6: Install Pegasus

Inside the Docker container:
```bash
# Pegasus may install as an Omniverse extension or pip package
# Try pip first:
cd /workspace/starlink/deps/pegasus
pip install -e .

# If no setup.py at root, check for extension structure:
# pip install -e extensions/pegasus.simulator/

# Verify import
python -c "from pegasus.simulator.logic.backends.backend import Backend; print('Pegasus OK')"
```

### Step 7: Verify Pegasus + Isaac Sim Together

```bash
python -c "
from isaacsim import SimulationApp
app = SimulationApp({'headless': True})
from pegasus.simulator.logic.vehicles.multirotor import Multirotor
print('Pegasus + Isaac Sim integration OK')
app.close()
"
```

---

## Session C: Validate Scene (2h)

### Step 8: Run the Standalone Launcher (Gravity Test)

```bash
# This spawns an Iris drone and lets it fall under gravity (no controller yet)
# The OODABackend stub provides basic hover thrust
python scripts/starlink_standalone.py --headless --num-steps 500
```

**What to look for:**
- "SimulationApp initialized" prints
- "Iris drone spawned" prints
- Drone position updates every 5s
- Position z-value should hover near 1.5m (if PID is working) or drop (gravity test)

### Step 9: GUI Mode (Optional — requires WSLg or X11 forwarding)

WSLg is built into Windows 11 22H2+ and should work automatically:
```bash
# Inside container — WSLg handles display forwarding
python scripts/starlink_standalone.py
# Isaac Sim window should appear via WSLg

# If WSLg doesn't work, fall back to VcXsrv:
# Install VcXsrv on Windows, then:
export DISPLAY=$(cat /etc/resolv.conf | grep nameserver | awk '{print $2}'):0
python scripts/starlink_standalone.py
```

### Step 10: Commit

```bash
# From WSL2 host (not inside container):
cd ~/project/starlink
git add -A
git commit -m "Day 1: Environment — Isaac Sim 5.1 + Pegasus v5.1 validated"
```

---

## WSL2 Performance Tips

### Memory Allocation

Create or edit `%USERPROFILE%\.wslconfig` on Windows:
```ini
[wsl2]
memory=16GB
swap=4GB
processors=8
```

This ensures WSL2 has enough RAM for Isaac Sim (which needs ~8GB+ for rendering).
Restart WSL2 after editing: `wsl --shutdown` from PowerShell.

### Docker Storage

Docker images (especially the 15GB Isaac Sim container) live in the WSL2 ext4 VHDX.
If your C: drive is tight, move the WSL2 VHDX to a larger drive:
```powershell
# PowerShell (stop WSL first):
wsl --shutdown
wsl --export Ubuntu-22.04 D:\wsl-backup\ubuntu.tar
wsl --unregister Ubuntu-22.04
wsl --import Ubuntu-22.04 D:\wsl\Ubuntu-22.04 D:\wsl-backup\ubuntu.tar
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `docker: Error response from daemon: Unknown runtime specified nvidia` | Run: `sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker` |
| `docker pull` fails with 401 | Login to NGC: `docker login nvcr.io` with API key from ngc.nvidia.com |
| `ImportError: No module named 'isaacsim'` | You're not inside the Isaac Sim container. Run `docker compose run starlink` |
| `ImportError: No module named 'pegasus'` | Pegasus not installed. Run `bash scripts/setup_pegasus.sh` inside container |
| `Segfault on SimulationApp()` | NVIDIA driver mismatch. Verify `nvidia-smi` works inside container |
| Isaac Sim GUI doesn't appear | WSLg or X11 issue. Use `--headless` flag, or verify `echo $DISPLAY` is set |
| `git submodule add` fails in container | Run from WSL2 host instead (container may not have git credentials) |
| Docker build is very slow | Verify you're in `~/project/starlink` (WSL2 native), NOT `/mnt/c/...` |
| `docker compose` not found | Install Docker Compose V2: `sudo apt-get install docker-compose-plugin` |

---

---

## Day 4 Asset Setup

Day 4 requires NVIDIA datacenter USD assets for the scene. These are large binary
packs that are NOT committed to git (gitignored under `assets/`).

### Selective Asset Copy

The full datacenter pack is ~10GB but we only need ~244MB of referenced assets.
The copy script traces USD reference chains (MDL → textures) to copy only what's
needed to WSL2 native FS for fast Docker I/O.

```bash
# If assets are on Windows at C:\Users\mel-x\project\starlink\assets\:
# They're accessible in WSL2 at /mnt/c/Users/mel-x/project/starlink/assets/
# But we copy selectively to WSL2 native FS (NOT symlink — Docker can't follow)

# The selective copy was done during Day 4 and lives at:
# ~/project/starlink/assets/datacenter/Assets/DigitalTwin/
#   ├── Assets/Datacenter/Racks/Rack_42U_A/     (rack geometry + SubUSDs)
#   ├── Assets/Datacenter/Facilities/Cable_Tray/ (cable tray geometry)
#   ├── Assets/Datacenter/Power_Distribution/    (PDU geometry)
#   └── Materials/                               (MDLs + referenced textures only)

# Docker volume mount (already in docker-compose.yml):
# ./assets:/workspace/starlink/assets:ro
```

### Building the Scene

```bash
docker compose run starlink
/isaac-sim/python.sh scripts/build_datacenter_scene.py
# Output: scenes/datacenter_v1.usda
```

### Running with Scene + Wind + Thermal

```bash
/isaac-sim/python.sh scripts/starlink_standalone.py --headless --num-steps 1000
# Loads datacenter scene, enables AC wind disturbance, logs PUE metrics
```

### Known: Vulkan Not Available in Headless Docker

Isaac Sim's Vulkan renderer fails in some WSL2 Docker configs (`ERROR_INCOMPATIBLE_DRIVER`).
PhysX falls back to CPU solver — **physics simulation still works correctly**.
Screenshots and RTX rendering require Vulkan to be resolved (WSLg or native display).

---

## Day 1 Success Checklist

- [ ] Repo migrated to `~/project/starlink` (WSL2 native ext4, NOT `/mnt/c/`)
- [ ] Docker Engine + nvidia-container-toolkit installed in WSL2
- [ ] Isaac Sim 5.1.0 container pulled and running
- [ ] `from isaacsim import SimulationApp` works
- [ ] Pegasus v5.1.0 cloned as submodule at deps/pegasus
- [ ] `from pegasus.simulator.logic.backends.backend import Backend` works
- [ ] `scripts/validate_environment.py` shows all critical checks passing
- [ ] `scripts/starlink_standalone.py --headless --num-steps 500` runs without crash
- [ ] Git commit: "Day 1: Environment — Isaac Sim 5.1 + Pegasus v5.1 validated"
