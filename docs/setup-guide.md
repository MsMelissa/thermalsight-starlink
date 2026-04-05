# Project Starlink — Day 1 Setup Guide

## What You Need

- **Machine:** Windows 11 + RTX 4090 (NVIDIA Driver 581.95+)
- **WSL2:** Ubuntu 22.04 (NOT Windows-native)
- **Docker:** Docker Engine in WSL2 (NOT Docker Desktop)
- **GPU passthrough:** nvidia-container-toolkit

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
# Navigate to project (adjust path to your WSL2 mount)
cd /mnt/c/Users/mel-x/project/starlink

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

Still inside the Docker container:
```bash
# Run the setup script
bash scripts/setup_pegasus.sh

# If git submodule fails inside container, do it from WSL2 host instead:
# cd /mnt/c/Users/mel-x/project/starlink
# git submodule add https://github.com/PegasusSimulator/PegasusSimulator.git deps/pegasus
# cd deps/pegasus && git checkout v5.1.0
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

### Step 9: GUI Mode (Optional — requires X11 forwarding)

If you want to see Isaac Sim's GUI from WSL2:
```bash
# On Windows, install VcXsrv or use WSLg (Windows 11 22H2+)
# WSLg should work automatically on recent Windows 11

# Inside container with X11:
export DISPLAY=:0
python scripts/starlink_standalone.py
# Isaac Sim window should appear
```

### Step 10: Save Scene and Commit

```bash
# Scene USD file created during Day 4. For now, commit the code:
cd /workspace/starlink
git add -A
git commit -m "Day 1: Environment — Isaac Sim 5.1 + Pegasus v5.1 validated"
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
| Isaac Sim GUI doesn't appear | X11 forwarding issue. Use `--headless` flag or install VcXsrv on Windows |
| `git submodule add` fails in container | Run from WSL2 host instead (container may not have git credentials) |

---

## Day 1 Success Checklist

- [ ] Docker Engine + nvidia-container-toolkit installed in WSL2
- [ ] Isaac Sim 5.1.0 container pulled and running
- [ ] `from isaacsim import SimulationApp` works
- [ ] Pegasus v5.1.0 cloned as submodule at deps/pegasus
- [ ] `from pegasus.simulator.logic.backends.backend import Backend` works
- [ ] `scripts/validate_environment.py` shows all critical checks passing
- [ ] `scripts/starlink_standalone.py --headless --num-steps 500` runs without crash
- [ ] Git commit: "Day 1: Environment — Isaac Sim 5.1 + Pegasus v5.1 validated"
