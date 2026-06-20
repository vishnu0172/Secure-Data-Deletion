"""
Pen Drive Setup Script
======================
Run this script to prepare a USB pen drive as a portable wipe station.
It copies the necessary files and creates launch scripts on the drive.

Usage:
    python setup_pendrive.py E          # Setup drive E: as wipe station
    python setup_pendrive.py E --full   # Also copy Python portable
"""

import os
import sys
import shutil
import platform
from pathlib import Path


def setup_pendrive(drive_letter: str, full: bool = False):
    """Set up a pen drive as a portable wipe station."""
    letter = drive_letter.rstrip(":\\").upper()
    drive_root = Path(f"{letter}:\\")

    if not drive_root.exists():
        print(f"ERROR: Drive {letter}: not found.")
        sys.exit(1)

    print(f"Setting up drive {letter}: as Portable Wipe Station...")
    print("=" * 50)

    # Create directory structure
    wipe_dir = drive_root / "SecureWipe"
    wipe_dir.mkdir(exist_ok=True)
    (wipe_dir / "wipe_certificates").mkdir(exist_ok=True)
    (wipe_dir / "wipe_logs").mkdir(exist_ok=True)

    # Copy the portable wipe UI
    src_file = Path(__file__).resolve().parent / "portable_wipe_ui.py"
    if src_file.exists():
        shutil.copy2(src_file, wipe_dir / "portable_wipe_ui.py")
        print(f"  Copied: portable_wipe_ui.py")
    else:
        print(f"  WARNING: {src_file} not found!")

    # Copy the CLI wipe tool too
    cli_file = Path(__file__).resolve().parent / "windows_pendrive_wipe.py"
    if cli_file.exists():
        shutil.copy2(cli_file, wipe_dir / "windows_pendrive_wipe.py")
        print(f"  Copied: windows_pendrive_wipe.py")

    # Create launch batch file at drive root
    bat_content = f'''@echo off
title Secure Data Wipe Station
color 0A
echo ==========================================
echo   SECURE DATA WIPE STATION
echo   NIST SP 800-88 Compliant
echo ==========================================
echo.
echo This pen drive is a portable wipe station.
echo It will detect drives on THIS computer and
echo allow you to securely erase them.
echo.
echo Certificates are saved to this pen drive.
echo.

REM Check if Python is available
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed on this computer.
    echo Please install Python 3.8+ from https://python.org
    echo.
    pause
    exit /b 1
)

REM Check Python version
python --version 2>&1

echo.
echo Choose mode:
echo   [1] GUI Mode (recommended)
echo   [2] Command Line Mode
echo   [3] GUI Mode as Administrator
echo   [4] Exit
echo.
set /p choice="Enter choice (1-4): "

if "%choice%"=="1" (
    python "%~dp0SecureWipe\\portable_wipe_ui.py"
) else if "%choice%"=="2" (
    python "%~dp0SecureWipe\\windows_pendrive_wipe.py"
) else if "%choice%"=="3" (
    powershell -Command "Start-Process python -ArgumentList '%~dp0SecureWipe\\portable_wipe_ui.py --admin' -Verb RunAs"
) else (
    exit /b 0
)

pause
'''
    bat_path = drive_root / "WIPE_STATION.bat"
    with open(bat_path, 'w') as f:
        f.write(bat_content)
    print(f"  Created: WIPE_STATION.bat (double-click to launch)")

    # Create admin launcher
    admin_bat = f'''@echo off
title Secure Wipe Station (Admin)
echo Requesting administrator privileges...
powershell -Command "Start-Process python -ArgumentList '%~dp0SecureWipe\\portable_wipe_ui.py --admin' -Verb RunAs"
'''
    admin_path = drive_root / "WIPE_ADMIN.bat"
    with open(admin_path, 'w') as f:
        f.write(admin_bat)
    print(f"  Created: WIPE_ADMIN.bat (runs as admin)")

    # Create a README on the drive
    readme = """# Portable Secure Wipe Station
## USB Drive Tool for NIST SP 800-88 Compliant Data Wiping

### How to Use

1. **Insert this pen drive** into any Windows PC
2. **Double-click** `WIPE_STATION.bat` to launch
3. **Select a drive** from the list (the host PC's drives)
4. **Choose a wipe method** (NIST Clear, Purge, DoD 3-Pass, etc.)
5. **Click WIPE** and confirm

### Files on This Drive

| File | Purpose |
|------|---------|
| `WIPE_STATION.bat` | Main launcher (double-click this) |
| `WIPE_ADMIN.bat` | Launch with admin privileges |
| `SecureWipe/portable_wipe_ui.py` | GUI application |
| `SecureWipe/windows_pendrive_wipe.py` | CLI tool |
| `SecureWipe/wipe_certificates/` | Saved certificates |
| `SecureWipe/wipe_logs/` | Session logs |

### Requirements
- Python 3.8+ must be installed on the host PC
- Administrator privileges needed for raw disk wipe
- "Cipher.exe" method works WITHOUT admin

### Wipe Methods
| Method | Passes | Security | Speed |
|--------|--------|----------|-------|
| NIST Clear | 1 | Standard | Fast |
| NIST Purge | 2 | High | Medium |
| DoD 3-Pass | 3 | High | Slow |
| DoD 7-Pass | 7 | Very High | Very Slow |
| Cipher.exe | 3 | Standard | Slow (no admin) |

### Safety
- System drive (C:) is automatically blocked
- This pen drive is automatically excluded from wipe targets
- Double confirmation required before any wipe
- All actions are logged to this pen drive
"""
    readme_path = drive_root / "README_WIPE_STATION.md"
    with open(readme_path, 'w') as f:
        f.write(readme)
    print(f"  Created: README_WIPE_STATION.md")

    # Create autorun.inf (may not work on modern Windows but harmless)
    autorun = f"""[AutoRun]
label=Secure Wipe Station
icon=shell32.dll,47
open=WIPE_STATION.bat
action=Launch Secure Wipe Station
"""
    autorun_path = drive_root / "autorun.inf"
    with open(autorun_path, 'w') as f:
        f.write(autorun)
    print(f"  Created: autorun.inf")

    print()
    print("=" * 50)
    print(f"  Pen drive {letter}: is now a Wipe Station!")
    print()
    print(f"  To use: insert into any PC and double-click")
    print(f"  WIPE_STATION.bat")
    print("=" * 50)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python setup_pendrive.py <DRIVE_LETTER>")
        print("Example: python setup_pendrive.py E")
        sys.exit(1)

    letter = sys.argv[1]
    full = "--full" in sys.argv
    setup_pendrive(letter, full)
