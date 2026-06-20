# SIH Secure Data Wiping - VM Setup, Run & Verification Guide

## Project Overview

This project provides **secure data wiping** for e-waste recycling with 3 components:

| Component | What it does | Language |
|-----------|-------------|----------|
| **New-Algorithm/** | NIST 800-88 compliant wiping algorithms (core logic) | Python |
| **Desktop-Application/** | PyQt6 GUI + C++ kernel-level wipe engine | C++ / Python |
| **Secure-Data-Wiping/** | Hardware detection CLI tool | C++ |

> **IMPORTANT**: The wiping algorithms are designed for **Linux** (uses kernel IOCTLs, `/dev/`, sysfs). The VM **must be Linux-based** to test real disk wiping. Python algorithm tests (on temp files) work on any OS.

### Does It Work?

| Component | Status | Notes |
|-----------|--------|-------|
| Python Algorithms | **Yes** — 15/15 tests pass | Imports, wipe simulation, certificates all work |
| Desktop GUI | **Yes on Linux** | Requires `libsecure_wipe_engine.so` (built via CMake) |
| Hardware Detection | **Yes on Linux** | Requires `sudo` for full device info |

### Supported Devices

| Category | Devices | Erase Methods |
|----------|---------|---------------|
| **PC Storage** | HDD (SATA/SAS), SSD (SATA/NVMe/M.2), SSHD, RAID, NAS/SAN | Zero-fill, pattern overwrite, ATA Secure Erase, NVMe Format/Sanitize, Crypto Erase, DoD 3/7-pass, Gutmann 35-pass |
| **Pen Drive / USB** | USB Flash Drives | Full overwrite + TRIM |
| **Memory Cards** | SD, MicroSD, eMMC, UFS | Flash overwrite, `mmc sanitize/erase`, UFS purge |
| **Mobile (Android)** | Phones & Tablets (eMMC/UFS internal, external SD, adopted storage) | Factory reset + crypto erase, ADB wipe, fastboot erase, direct overwrite (root), custom recovery |
| **Optical Media** | CD/DVD/Blu-ray (rewritable) | `dvd+rw-format` |
| **Magnetic Tape** | Tape drives | Degaussing, `mt` erase |

### NIST 800-88 Compliance Levels

| Level | What It Does | Use Case |
|-------|-------------|----------|
| **Clear** | Single-pass overwrite with zeros | Reuse within same org |
| **Purge** | Crypto erase or hardware secure erase | Selling/donating/recycling |
| **Destroy** | Flag for physical destruction | Classified data |

---

## Part 1: VM Setup (Ubuntu 22.04 LTS — Recommended)

### 1.1 Create the VM

Use **VirtualBox**, **VMware**, or **Hyper-V**:

| Setting | Recommended Value |
|---------|-------------------|
| OS | Ubuntu 22.04 or 24.04 LTS (64-bit) |
| RAM | 4 GB minimum (8 GB recommended) |
| Disk | 40 GB (dynamic allocation) |
| CPU | 2+ cores |
| Network | NAT (for package downloads) |

**To test disk wiping on a virtual disk:**
1. After creating the VM, add a **secondary virtual hard disk** (2-10 GB)
2. In VirtualBox: Settings → Storage → Add Hard Disk → Create New → 5GB VDI
3. This secondary disk (will appear as `/dev/sdb`) can be safely wiped

### 1.2 Install Ubuntu

1. Download Ubuntu 22.04 LTS ISO: https://ubuntu.com/download/desktop
2. Boot the VM from the ISO and install normally
3. After install, open a terminal

### 1.3 Clone/Copy the Project

```bash
# Option A: If using Git
sudo apt install git
git clone <your-repo-url> ~/SIH
cd ~/SIH

# Option B: Copy from host via shared folder
# In VirtualBox: Devices → Shared Folders → Add folder path to SIH project
sudo mount -t vboxsf SIH_Share ~/SIH
# OR use drag & drop / USB drive
```

---

## Part 2: Automated Setup (Recommended)

```bash
cd ~/SIH
chmod +x setup_linux.sh
./setup_linux.sh
```

This script will:
- Install all system packages (cmake, openssl, jsoncpp, hdparm, nvme-cli, etc.)
- Create a Python virtual environment (`.venv/`)
- Install all Python dependencies
- Build the C++ secure wipe engine (`libsecure_wipe_engine.so`)
- Build the hardware detection tool

---

## Part 3: Manual Setup (If Automated Fails)

### 3.1 System Packages

```bash
sudo apt update && sudo apt upgrade -y

# Build tools
sudo apt install -y build-essential cmake g++

# C++ libraries
sudo apt install -y libssl-dev libjsoncpp-dev

# Python
sudo apt install -y python3 python3-pip python3-venv

# Disk tools (for real device wiping)
sudo apt install -y hdparm nvme-cli smartmontools

# Android tools (optional)
sudo apt install -y adb fastboot

# Data recovery testing (optional)
sudo apt install -y testdisk
```

### 3.2 Python Virtual Environment

```bash
cd ~/SIH
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 3.3 Build C++ Engine

```bash
cd ~/SIH/Desktop-Application
mkdir -p build && cd build
cmake .. -DCMAKE_BUILD_TYPE=Release
make -j$(nproc)

# Verify
ls -la libsecure_wipe_engine.so
# Should show the shared library file
```

### 3.4 Build Hardware Detection Tool

```bash
cd ~/SIH/Secure-Data-Wiping
mkdir -p build && cd build
cmake .. -DCMAKE_BUILD_TYPE=Release
make -j$(nproc)

# Verify
ls -la secure_wipe_detect
```

---

## Part 4: Running the Project

### 4.1 Run All Tests (Quick Verification)

```bash
cd ~/SIH
source .venv/bin/activate

# Quick smoke test
python3 run_tests.py --quick

# Full test suite
python3 run_tests.py

# Algorithm tests only
python3 run_tests.py --algorithms
```

**Expected output:**
```
 [PASS] Python >= 3.8
 [PASS] Package: PyQt6
 [PASS] Package: psutil
 [PASS] Import reusable_secure_wipe.ReusableSecureWipe
 [PASS] Import nist_800_88_sanitization.NIST80088Sanitization
 [PASS] Wipe execution
 [PASS] Data overwritten
 ...
 *** ALL TESTS PASSED ***
```

### 4.2 Run the GUI Application

```bash
cd ~/SIH/Desktop-Application/src/gui
source ~/SIH/.venv/bin/activate

# Basic launch (device detection works without root)
python3 main_crossplatform.py

# Full functionality (requires root for actual wiping)
sudo ~/SIH/.venv/bin/python3 main_crossplatform.py
```

**What to expect:**
- A PyQt6 window showing detected storage devices
- Device list with name, type, size, model, serial
- Auto-refresh every 10 seconds
- Ability to select a device and choose wipe method
- Progress bar during wiping

### 4.3 Run Individual Algorithms

```bash
cd ~/SIH/New-Algorithm
source ~/SIH/.venv/bin/activate

# --- Test the reusable secure wipe ---
python3 test_reusable_wipe.py

# --- Test ultimate unified algorithm ---
python3 test_ultimate_algorithm.py

# --- Run algorithm evaluation/benchmark ---
python3 evaluate_algorithms.py

# --- Run usage examples (creates temp files, wipes them) ---
python3 usage_examples.py
```

### 4.4 Run NIST 800-88 Sanitization (on a real/virtual disk)

```bash
# !! WARNING: This DESTROYS data. Use only on the secondary test disk !!

# First, identify your test disk
lsblk
# Look for the secondary disk, e.g., /dev/sdb (NOT /dev/sda!)

# Clear level (basic overwrite)
sudo python3 nist_800_88_sanitization.py /dev/sdb --type clear

# Purge level (cryptographic/secure erase)
sudo python3 nist_800_88_sanitization.py /dev/sdb --type purge

# Destroy level (marks for physical destruction)
sudo python3 nist_800_88_sanitization.py /dev/sdb --type destroy
```

### 4.5 Run Hardware Detection Tool

```bash
# Detect all storage devices and their capabilities
sudo ~/SIH/Secure-Data-Wiping/build/secure_wipe_detect
```

**Expected output:**
- Lists all block devices (sda, sdb, nvme0n1, etc.)
- Shows HPA/DCO analysis for HDDs
- Shows NVMe security features
- Lists USB devices and mobile phones

---

## Part 5: Testing on a Virtual Disk (Safe Testing)

### 5.1 Create a Virtual Test File

If you don't have a secondary virtual disk, create a file-based test:

```bash
cd ~/SIH/New-Algorithm

# Create a 100MB test "disk" file
dd if=/dev/urandom of=/tmp/test_disk.img bs=1M count=100

# Wipe it with the unified algorithm
python3 -c "
from unified_complete_destruction import UnifiedCompleteDestruction
wiper = UnifiedCompleteDestruction()
result = wiper.destroy_device('/tmp/test_disk.img')
print('Success:', result.get('success'))
print('Certificate:', result.get('certificate_id'))
"

# Verify it's wiped
xxd /tmp/test_disk.img | head -20
# Should show all zeros (00 00 00 ...) after wiping
```

### 5.2 Test with Virtual Disk Benchmark Script

```bash
cd ~/SIH/New-Algorithm
python3 test_virtual_disks.py
```

This creates virtual disk images in `$TMPDIR/wipe_tests/` and benchmarks wiping speed.

### 5.3 Test on Secondary Virtual Hard Disk

```bash
# 1. Identify the test disk (added in VM settings)
lsblk
# Example output:
#   sda    30G   (system disk - DO NOT TOUCH)
#   sdb     5G   (test disk - safe to wipe)

# 2. Write known data to it
sudo dd if=/dev/urandom of=/dev/sdb bs=1M count=100

# 3. Wipe with NIST algorithm
cd ~/SIH/New-Algorithm
sudo python3 nist_800_88_sanitization.py /dev/sdb --type clear

# 4. Verify wipe
sudo xxd /dev/sdb | head -30
# Should show all zeros

# 5. Try to recover data (should fail = good!)
sudo testdisk /dev/sdb
# OR
sudo photorec /dev/sdb
# Should find ZERO recoverable files
```

---

## Part 6: Verification Checklist

| # | Test | Command | Expected |
|---|------|---------|----------|
| 1 | Python env works | `python3 --version` | 3.8+ |
| 2 | Dependencies installed | `pip list \| grep PyQt6` | Shows PyQt6 |
| 3 | C++ engine built | `ls Desktop-Application/build/libsecure_wipe_engine.so` | File exists |
| 4 | Detection tool built | `ls Secure-Data-Wiping/build/secure_wipe_detect` | File exists |
| 5 | Algorithms import | `python3 run_tests.py --quick` | All PASS |
| 6 | Unit tests pass | `python3 run_tests.py --algorithms` | All PASS |
| 7 | GUI launches | `python3 Desktop-Application/src/gui/main_crossplatform.py` | Window opens |
| 8 | Temp file wipe works | See section 5.1 above | Data zeroed |
| 9 | NIST cert generated | Check `New-Algorithm/nist_800_88_cert_*.json` | Valid JSON |
| 10 | Real disk wipe | See section 5.3 (with secondary disk) | Data unrecoverable |

---

## Troubleshooting

### "ModuleNotFoundError: No module named 'PyQt6'"
```bash
source ~/SIH/.venv/bin/activate
pip install PyQt6
```

### "libsecure_wipe_engine.so not found"
```bash
cd ~/SIH/Desktop-Application/build
cmake .. -DCMAKE_BUILD_TYPE=Release
make -j$(nproc)
```
If cmake fails with "jsoncpp not found":
```bash
sudo apt install libjsoncpp-dev
```

### "Permission denied" when wiping
```bash
# Must run as root for real device wiping
sudo python3 <script>.py
```

### GUI doesn't show devices
- Ensure you're running on Linux (device detection reads `/sys/block/`)
- The GUI still launches on Windows but won't detect Linux block devices
- On Linux without root, device details may be limited

### qrcode/numpy ImportError
```bash
pip install qrcode[pil] numpy Pillow
```

### "dd: command not found" (Windows)
- The `test_virtual_disks.py` creates virtual disks using `dd` (Linux only)
- On Windows, it falls back to creating smaller Python-only test files

---

## Architecture Summary

```
┌─────────────────────────────────────────────────────┐
│                  SIH Project                         │
├─────────────────────────────────────────────────────┤
│                                                      │
│  New-Algorithm/           (Python - algorithms)      │
│  ├── nist_800_88_sanitization.py   ← NIST compliant │
│  ├── reusable_secure_wipe.py       ← Reusable wipe  │
│  ├── ultimate_unified_algorithm.py ← Full featured   │
│  ├── unified_complete_destruction.py                 │
│  ├── android_destruction.py                          │
│  ├── test_reusable_wipe.py         ← Unit tests     │
│  └── NIST-Strict/                                    │
│      └── nist_compliant_wipe.py    ← Strict NIST    │
│                                                      │
│  Desktop-Application/     (C++ + Python GUI)         │
│  ├── src/core/secure_wipe_engine.cpp  ← C++ kernel  │
│  ├── src/gui/main_crossplatform.py    ← PyQt6 GUI   │
│  ├── src/gui/secure_wipe_bridge*.py   ← C++ bridge  │
│  └── build/libsecure_wipe_engine.so   ← Built lib   │
│                                                      │
│  Secure-Data-Wiping/      (C++ CLI tool)             │
│  └── main.cpp             ← Device detection         │
│                                                      │
│  run_tests.py              ← Master test runner      │
│  setup_linux.sh            ← Automated Linux setup   │
│  requirements.txt          ← All Python deps         │
│  pyproject.toml            ← Python project config   │
└─────────────────────────────────────────────────────┘
```
