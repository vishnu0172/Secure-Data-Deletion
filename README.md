# SIH Secure Data Wiping — Sustainable E-Waste Management

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/Python-3.8%2B-blue)](https://www.python.org/)
[![Standard](https://img.shields.io/badge/Standard-NIST%20SP%20800--88-green)](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-88r1.pdf)
[![Platform](https://img.shields.io/badge/Platform-Linux-orange)]()

## Problem Statement

India generates over **1.75 million tonnes** of e-waste annually. Approximately **₹50,000 crore** worth of IT assets are hoarded by organizations because they fear data leaks from discarded devices. This project provides **certified, NIST-compliant data erasure** so devices can be safely **recycled or resold** instead of being stockpiled or dumped.

---

## Project Overview

A unified secure data wiping system with **4 components**:

| Component | Purpose | Language |
|-----------|---------|----------|
| **New-Algorithm/** | NIST 800-88 compliant wiping algorithms (core logic) | Python |
| **Desktop-Application/** | Desktop GUI (tkinter + PyQt6) + C++ kernel-level wipe engine | C++ / Python |
| **PenDrive-Wipe/** | Portable USB wipe station — plug into any PC and wipe | Python |
| **Secure-Data-Wiping/** | Hardware detection CLI tool | C++ |

---

## Does It Work?

| Component | Status | Tested On |
|-----------|--------|-----------|
| **Python Algorithms** | **Yes** — all 8 modules import, wipe simulation passes, certificates generate correctly | Windows + Linux |
| **Desktop Wipe UI** | **Yes** — tkinter GUI detects drives, shows hardware info, performs wiping with progress | Windows + Linux |
| **Desktop PyQt6 GUI** | **Yes on Linux** — C++ engine requires Linux kernel headers; GUI launches, detects devices, performs wiping | Ubuntu 22.04+ |
| **PenDrive Wipe Station** | **Yes** — portable UI and CLI wipe tool, Win32 raw volume API, NIST certificates | Windows |
| **Hardware Detection** | **Yes on Linux** — full device detection via sysfs, `hdparm`, `nvme-cli`, SMART | Ubuntu/Arch Linux |

> **Key Point**: Real disk wiping (raw device-level `/dev/sda`, NVMe commands, ATA Secure Erase) works **only on Linux**. The Python algorithms can wipe *files* on any OS, but kernel-level operations require Linux IOCTLs.

---

## Supported Device Types & Erasure Methods

### PC / Desktop / Server Storage

| Device Type | Erase Methods | Tools Used |
|-------------|---------------|------------|
| **HDD (SATA/SAS)** | Zero-fill, pattern overwrite, ATA Secure Erase, DoD 3-pass/7-pass, Gutmann 35-pass | `hdparm --security-erase`, direct `/dev/sdX` writes |
| **SSD (SATA)** | TRIM + overwrite, ATA Secure Erase, Crypto Erase | `hdparm`, `blkdiscard` |
| **SSD (NVMe / M.2)** | NVMe Format, NVMe Sanitize, Crypto Erase | `nvme format`, `nvme sanitize` |
| **SSHD (Hybrid)** | Combined HDD + SSD methods | Both approaches applied |
| **RAID Arrays** | Per-disk wipe + RAID metadata destruction | `mdadm` + individual disk wipe |
| **NAS / SAN** | Network-attached storage sanitization | Enterprise-level erasure |

### Portable / Removable Storage (Pen Drive, SD Cards, etc.)

| Device Type | Erase Methods | Tools Used |
|-------------|---------------|------------|
| **USB Flash Drive (Pen Drive)** | Full overwrite + TRIM (if supported) | Direct writes to `/dev/sdX` |
| **SD / MicroSD Cards** | Flash-specific overwrite, `mmc sanitize` | `mmc` command or direct overwrite |
| **eMMC (embedded flash)** | `mmc sanitize`, `mmc erase` | Hardware commands via `mmc` tool |
| **UFS (Universal Flash Storage)** | UFS purge commands | Device-specific commands |

### Mobile Devices (Android Phones & Tablets)

| Device Type | Erase Methods | Tools Used |
|-------------|---------------|------------|
| **Android (eMMC storage)** | Factory reset + crypto erase, ADB wipe, overwrite | `adb` / `fastboot` over USB |
| **Android (UFS storage)** | Same + UFS-specific commands | `adb` with root access |
| **External SD in phone** | Direct overwrite via ADB | `adb shell dd` commands |
| **Adopted Storage** | Crypto erase (already encrypted — destroys encryption key) | ADB discard commands |

**Android erasure methods available:**
- **Factory Reset + Crypto Erase** — for encrypted devices, triggers encryption key destruction
- **ADB Wipe** — `adb reboot recovery` → wipe data partition
- **Fastboot Erase** — `fastboot erase userdata` → partition-level erase
- **Direct Overwrite** — requires root; writes zeros/random data to raw storage
- **Custom Recovery Wipe** — via TWRP or similar recovery

**Requirements for Android wiping:**
1. USB Debugging enabled on the phone
2. Device connected via USB cable
3. ADB drivers installed on the host machine
4. (Optional) Root access for direct storage overwrite

### Optical & Magnetic Media

| Device Type | Erase Methods | Tools Used |
|-------------|---------------|------------|
| **CD / DVD / Blu-ray** (rewritable) | Format / overwrite | `dvd+rw-format` |
| **Magnetic Tape** | Degaussing flag, tape erase | `mt` command |

---

## NIST 800-88 Compliance

The project implements all 3 NIST SP 800-88 Rev. 1 sanitization levels:

| Level | What It Does | When To Use | Example |
|-------|-------------|-------------|---------|
| **Clear** | Single-pass overwrite with zeros | Reusing device within same organization | Reassigning a laptop to another employee |
| **Purge** | Crypto erase or hardware secure erase commands | Selling, donating, or recycling device | Sending old servers to an e-waste recycler |
| **Destroy** | Marks device for physical destruction (shredding/degaussing) | Classified or highly sensitive data | Government/military equipment disposal |

### Certificates

After every wipe, a **tamper-proof JSON certificate** is generated containing:
- Unique certificate ID
- SHA-256 cryptographic hash proof
- Device serial number and model
- Timestamp (start/end)
- Sanitization method and level used
- Verification results
- Digital signature

Example certificate: [`nist_800_88_cert_4359DEA9D9901D39.json`](New-Algorithm/certificates/nist_800_88_cert_4359DEA9D9901D39.json)

---

## Current Limitations

| Feature | Status |
|---------|--------|
| Windows kernel-level wiping | Not implemented — C++ engine is Linux-only |
| iOS / iPhone wiping | Not supported — only Android via ADB |
| Remote / network wiping | Not implemented |
| Physical destruction | Software can only *flag* for destruction — cannot physically shred a drive |
| HPA/DCO removal on Windows | Requires Linux `hdparm` |
| Non-rooted Android overwrite | Limited to factory reset + crypto erase (no raw overwrite without root) |

---

## Project Structure

```
SIH/
├── README.md                              ← This file
├── requirements.txt                       ← All Python dependencies
├── pyproject.toml                         ← Python project configuration
├── setup_linux.sh                         ← Automated Linux VM setup script
├── run_tests.py                           ← Master test runner
├── SETUP_AND_RUN_GUIDE.md                 ← Full VM setup & run instructions
│
├── New-Algorithm/                         ← Core wiping algorithms (Python)
│   ├── algorithms/                        ← Algorithm implementations
│   │   ├── nist_800_88_sanitization.py    ←   NIST 800-88 compliant wipe
│   │   ├── reusable_secure_wipe.py        ←   Wipe with drive reusability
│   │   ├── enhanced_reusable_wipe.py      ←   Enhanced verification
│   │   ├── ultimate_unified_algorithm.py  ←   Full-featured (AI, blockchain, QR)
│   │   ├── unified_complete_destruction.py←   100% destruction (no reuse)
│   │   ├── unified_multi_device_destruction.py ← Multi-device support
│   │   ├── android_destruction.py         ←   Android wiping via ADB
│   │   ├── evaluate_algorithms.py         ←   Benchmark & compare
│   │   └── NIST-Strict/
│   │       └── nist_compliant_wipe.py     ←   Strict NIST single-pass
│   ├── tests/                             ← Unit & integration tests
│   │   ├── test_reusable_wipe.py
│   │   ├── test_ultimate_algorithm.py
│   │   └── test_virtual_disks.py
│   ├── examples/                          ← Usage examples
│   │   └── usage_examples.py
│   ├── certificates/                      ← Generated NIST certificates
│   │   └── nist_800_88_cert_*.json
│   ├── docs/                              ← Algorithm documentation
│   │   ├── ALGORITHM.md, ALGORITHM_ANALYSIS.md
│   │   ├── COMPLEXITY_ANALYSIS.md, SPEED_COMPARISON.md
│   │   └── ... (14 analysis documents)
│   ├── requirements.txt
│   └── README.md
│
├── Desktop-Application/                   ← Desktop GUI application
│   ├── src/
│   │   ├── core/
│   │   │   └── secure_wipe_engine.cpp     ← C++ kernel-level wipe engine
│   │   └── gui/
│   │       ├── wipe_ui.py                 ← Desktop wipe UI (tkinter)
│   │       ├── main_crossplatform.py      ← PyQt6 GUI (cross-platform)
│   │       ├── main.py                    ← PyQt6 GUI (Linux-focused)
│   │       └── secure_wipe_bridge*.py     ← Python ↔ C++ bridge (ctypes)
│   ├── tests/
│   │   └── gui/                           ← GUI test scripts
│   │       ├── test_detection.py
│   │       ├── test_wipe.py, test_wipe_mock.py, test_wipe_patched.py
│   │       └── validate_secure_wipe.py
│   ├── include/core/
│   │   └── secure_wipe_engine.hpp         ← C++ engine header
│   ├── CMakeLists.txt, build.sh
│   └── requirements.txt
│
├── PenDrive-Wipe/                         ← Portable USB wipe station
│   ├── portable_wipe_ui.py                ← GUI — runs from pen drive
│   ├── windows_pendrive_wipe.py           ← CLI wipe tool
│   ├── setup_pendrive.py                  ← Deploy wipe station to USB
│   ├── certificates/                      ← Certificates saved here
│   └── logs/                              ← Session logs saved here
│
└── Secure-Data-Wiping/                    ← Hardware detection CLI (C++)
    ├── main.cpp
    ├── CMakeLists.txt
    └── Makefile
```

---

## Quick Start

### On Linux (Full functionality)

```bash
# Automated setup
chmod +x setup_linux.sh
./setup_linux.sh

# Run tests
source .venv/bin/activate
python3 run_tests.py

# Launch Desktop GUI
cd Desktop-Application/src/gui
python3 wipe_ui.py

# Launch PyQt6 GUI (if PyQt6 installed)
python3 main_crossplatform.py

# Wipe a device (CAUTION: destroys data!)
sudo python3 New-Algorithm/algorithms/nist_800_88_sanitization.py /dev/sdb --type clear
```

### On Windows (Algorithm testing + Desktop UI + Pen Drive Wipe)

```powershell
pip install -r requirements.txt
python run_tests.py --algorithms

# Launch Desktop Wipe UI
python Desktop-Application/src/gui/wipe_ui.py

# Launch as Administrator (needed for raw disk wipe)
python Desktop-Application/src/gui/wipe_ui.py --admin
```

#### Wipe a USB Pen Drive on Windows

> **WARNING**: This permanently destroys all data on the selected drive. Run as Administrator.

```powershell
# CLI tool
python PenDrive-Wipe/windows_pendrive_wipe.py --list          # List drives
python PenDrive-Wipe/windows_pendrive_wipe.py --wipe E         # Wipe drive E:
python PenDrive-Wipe/windows_pendrive_wipe.py --wipe E --level purge

# GUI tool (portable — can run from the pen drive itself)
python PenDrive-Wipe/portable_wipe_ui.py
python PenDrive-Wipe/portable_wipe_ui.py --admin               # With admin
```

#### Deploy a Portable Wipe Station to USB

```powershell
# Set up drive F: as a self-contained wipe station
python PenDrive-Wipe/setup_pendrive.py F

# Then on any PC: insert the USB → double-click WIPE_STATION.bat
```

After wiping, a JSON certificate is generated as proof of sanitization.

See [SETUP_AND_RUN_GUIDE.md](SETUP_AND_RUN_GUIDE.md) for complete VM setup instructions.

---

## How Each Component Works

### 1. New-Algorithm (Python) — `New-Algorithm/algorithms/`
The core logic. Each script operates on a device path (e.g., `/dev/sda` or a file path). It:
1. **Detects device type** — reads `/sys/block/` to identify HDD vs SSD vs NVMe vs USB
2. **Checks device health** — SMART status, HPA/DCO hidden areas
3. **Selects optimal wipe method** — based on device type and requested NIST level
4. **Executes wipe** — pattern overwrite, crypto erase, or hardware commands
5. **Verifies erasure** — reads back sectors and checks for residual data
6. **Generates certificate** — JSON file with cryptographic proof of sanitization

### 2. Desktop-Application (C++ + Python GUI) — `Desktop-Application/`
- **Desktop Wipe UI** (`wipe_ui.py`): Tkinter-based GUI that detects all system drives, displays hardware info, lets user pick a wipe algorithm (NIST Clear/Purge, DoD 3/7-pass, Gutmann 35-pass), and wipes with progress tracking and certificate generation. Works on Windows (no extra dependencies).
- **C++ Engine** (`secure_wipe_engine.cpp`): Performs kernel-level operations using Linux IOCTLs (`O_DIRECT`, `BLKGETSIZE64`, ATA/NVMe commands). Compiled to `libsecure_wipe_engine.so`.
- **Python Bridge** (`secure_wipe_bridge.py`): Uses `ctypes` to call the C++ engine from Python.
- **PyQt6 GUI** (`main_crossplatform.py`): Shows detected devices, lets user select and wipe with progress bar, activity log, and safety confirmations.

### 3. PenDrive-Wipe (Portable USB Station) — `PenDrive-Wipe/`
A self-contained wipe station you deploy to a USB pen drive:
- **Portable UI** (`portable_wipe_ui.py`): Insert the USB into ANY PC → run the UI → select host PC drives to wipe → certificates/logs saved back to the USB drive.
- **CLI Tool** (`windows_pendrive_wipe.py`): Command-line wipe tool using Win32 API (`CreateFileW`, `WriteFile`) for raw volume access.
- **Setup Script** (`setup_pendrive.py`): Deploys the wipe station to any USB drive with launcher batch files, auto-run config, and README.
- Safety: automatically detects and excludes itself (the pen drive) and the system drive from wipe targets.

### 4. Secure-Data-Wiping (C++ CLI) — `Secure-Data-Wiping/`
Standalone hardware detection tool. Scans `/sys/block/`, uses `hdparm`, `nvme-cli`, and `smartctl` to report:
- All connected storage devices with size, model, serial
- HPA/DCO hidden protected areas on HDDs
- NVMe security features (crypto erase support, sanitize support)
- USB device details and mobile phone detection

---

## License

MIT License — see individual component READMEs for details.
