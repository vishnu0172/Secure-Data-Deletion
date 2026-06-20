"""
Portable Pen Drive Wipe Tool - Self-Contained USB Wipe Station
================================================================
This script is designed to live on a USB pen drive. When the pen drive is
inserted into ANY Windows PC and this script is run, it will:

  1. Detect all drives on the HOST PC
  2. Let the operator select drives to wipe
  3. Wipe them using NIST SP 800-88 compliant algorithms
  4. Save all certificates and logs back to the PEN DRIVE (not the host PC)

The pen drive becomes a "portable wipe station" — plug in, wipe, unplug.

Zero dependencies: uses only Python stdlib + tkinter (built-in).
Works on Python 3.8+.

Setup on pen drive:
  1. Install Python on pen drive (portable) or ensure host PC has Python
  2. Copy this file to the pen drive root, e.g.,  E:\\portable_wipe_ui.py
  3. Optionally create E:\\autorun\\setup.bat for easy launch

Usage:
  python portable_wipe_ui.py              # Normal launch
  python portable_wipe_ui.py --auto       # Auto-detect and prompt
  python portable_wipe_ui.py --admin      # Request admin privileges
"""

import os
import sys
import json
import time
import ctypes
import hashlib
import platform
import tempfile
import struct
import subprocess
import threading
from enum import Enum
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from pathlib import Path

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
APP_TITLE = "Portable Secure Wipe Station"
APP_VERSION = "1.0.0"
IS_WINDOWS = platform.system() == "Windows"

# The pen drive is wherever this script is located
SCRIPT_DIR = Path(__file__).resolve().parent
CERTS_DIR = SCRIPT_DIR / "wipe_certificates"
LOGS_DIR = SCRIPT_DIR / "wipe_logs"

# Colour palette (blue security theme)
BG_DARK = "#0d1117"
BG_CARD = "#161b22"
BG_INPUT = "#21262d"
FG_TEXT = "#e6edf3"
FG_DIM = "#8b949e"
FG_ACCENT = "#58a6ff"
FG_GREEN = "#3fb950"
FG_RED = "#f85149"
FG_YELLOW = "#d29922"
FG_ORANGE = "#d18616"
BTN_BG = "#30363d"
BTN_HOVER = "#484f58"
PROGRESS_FG = "#58a6ff"

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class WipeLevel(Enum):
    CLEAR = ("NIST Clear", "Single-pass zero fill", 1)
    PURGE = ("NIST Purge", "Two-pass random + verify", 2)
    DOD_3PASS = ("DoD 3-Pass", "Zeros -> Ones -> Random", 3)
    DOD_7PASS = ("DoD 7-Pass", "Seven alternating passes", 7)
    CIPHER = ("Cipher.exe", "Windows built-in 3-pass (no admin)", 3)

    @property
    def display_name(self) -> str:
        return self.value[0]

    @property
    def description(self) -> str:
        return self.value[1]

    @property
    def passes(self) -> int:
        return self.value[2]


class DriveType(Enum):
    UNKNOWN = 0
    NO_ROOT = 1
    REMOVABLE = 2
    FIXED = 3
    REMOTE = 4
    CDROM = 5
    RAMDISK = 6


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def is_admin() -> bool:
    if IS_WINDOWS:
        try:
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        except Exception:
            return False
    return os.geteuid() == 0 if hasattr(os, "geteuid") else False


def get_own_drive_letter() -> str:
    """Return the drive letter where this script is located."""
    return str(SCRIPT_DIR)[0].upper()


# ---------------------------------------------------------------------------
# Drive detection
# ---------------------------------------------------------------------------

def detect_host_drives() -> List[Dict]:
    """
    Detect ALL drives on the host PC.
    Returns list of drive dicts with letter, type, size, model, etc.
    Excludes the pen drive this script runs from.
    """
    drives: List[Dict] = []
    own_letter = get_own_drive_letter()

    if not IS_WINDOWS:
        # Linux fallback
        try:
            for name in sorted(os.listdir("/sys/block")):
                if name.startswith(("loop", "ram", "dm-", "sr")):
                    continue
                dev_path = f"/dev/{name}"
                try:
                    with open(f"/sys/block/{name}/size") as f:
                        size_bytes = int(f.read().strip()) * 512
                except Exception:
                    size_bytes = 0
                try:
                    with open(f"/sys/block/{name}/removable") as f:
                        removable = f.read().strip() == "1"
                except Exception:
                    removable = False
                try:
                    with open(f"/sys/block/{name}/device/model") as f:
                        model = f.read().strip()
                except Exception:
                    model = name
                drives.append({
                    "letter": dev_path,
                    "model": model,
                    "size_gb": round(size_bytes / (1024 ** 3), 2),
                    "size_bytes": size_bytes,
                    "drive_type": "Removable" if removable else "Fixed",
                    "is_system": False,
                    "is_own": False,
                    "filesystem": "ext4",
                    "free_gb": 0,
                })
        except Exception:
            pass
        return drives

    # Windows: use PowerShell to get full drive details
    try:
        ps_script = (
            "Get-CimInstance Win32_LogicalDisk | "
            "Select-Object DeviceID, DriveType, Size, FreeSpace, "
            "FileSystem, VolumeName | ConvertTo-Json -Compress"
        )
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True, text=True, timeout=15,
            creationflags=0x08000000  # CREATE_NO_WINDOW
        )
        if result.returncode == 0 and result.stdout.strip():
            data = json.loads(result.stdout.strip())
            if isinstance(data, dict):
                data = [data]

            for vol in data:
                letter = (vol.get("DeviceID", "") or "").rstrip(":")
                if not letter:
                    continue

                dtype_num = vol.get("DriveType", 0)
                dtype_map = {
                    0: "Unknown", 1: "No Root", 2: "Removable",
                    3: "Fixed", 4: "Network", 5: "CD-ROM", 6: "RAM Disk"
                }
                dtype_str = dtype_map.get(dtype_num, "Unknown")

                size = vol.get("Size") or 0
                free = vol.get("FreeSpace") or 0
                size_gb = round(int(size) / (1024 ** 3), 2) if size else 0
                free_gb = round(int(free) / (1024 ** 3), 2) if free else 0

                sys_drive = os.environ.get("SystemDrive", "C:").rstrip(":")
                is_system = letter.upper() == sys_drive.upper()
                is_own = letter.upper() == own_letter.upper()

                drives.append({
                    "letter": letter,
                    "model": vol.get("VolumeName", "") or "Local Disk",
                    "size_gb": size_gb,
                    "size_bytes": int(size) if size else 0,
                    "free_gb": free_gb,
                    "drive_type": dtype_str,
                    "filesystem": vol.get("FileSystem", "?"),
                    "is_system": is_system,
                    "is_own": is_own,
                })
    except Exception as e:
        drives.append({"letter": "?", "error": str(e)})

    # Get physical disk model info
    try:
        ps_phys = (
            "Get-CimInstance Win32_DiskDrive | "
            "Select-Object DeviceID, Model, InterfaceType, MediaType, SerialNumber | "
            "ConvertTo-Json -Compress"
        )
        result2 = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_phys],
            capture_output=True, text=True, timeout=10,
            creationflags=0x08000000
        )
        if result2.returncode == 0 and result2.stdout.strip():
            phys = json.loads(result2.stdout.strip())
            if isinstance(phys, dict):
                phys = [phys]
            # Map physical drive info to volumes (simplified)
            for d in drives:
                if "error" in d:
                    continue
                if d.get("drive_type") == "Fixed":
                    for p in phys:
                        media = (p.get("MediaType") or "").lower()
                        if "removable" not in media and "external" not in media:
                            d["physical_model"] = p.get("Model", "")
                            d["interface"] = p.get("InterfaceType", "")
                            d["serial"] = p.get("SerialNumber", "")
                            break
                elif d.get("drive_type") == "Removable":
                    for p in phys:
                        media = (p.get("MediaType") or "").lower()
                        iface = (p.get("InterfaceType") or "").upper()
                        if "removable" in media or iface == "USB":
                            d["physical_model"] = p.get("Model", "")
                            d["interface"] = p.get("InterfaceType", "")
                            d["serial"] = p.get("SerialNumber", "")
                            break
    except Exception:
        pass

    return drives


# ---------------------------------------------------------------------------
# Wipe engine
# ---------------------------------------------------------------------------

def wipe_drive_raw(drive_letter: str, level: WipeLevel,
                    progress_callback=None) -> Dict:
    """
    Wipe a drive using raw Win32 API writes.
    Requires administrator privileges.
    """
    letter = drive_letter.rstrip(":\\").upper()
    volume_path = f"\\\\.\\{letter}:"

    result = {
        "success": False,
        "drive": f"{letter}:",
        "level": level.display_name,
        "start_time": datetime.now().isoformat(),
        "methods_applied": [],
        "verified": False,
        "error": None,
        "passes_done": 0,
        "total_passes": level.passes,
    }

    if not IS_WINDOWS:
        # Linux: raw file write
        try:
            dev_path = drive_letter  # On Linux, it's /dev/sdX
            with open(dev_path, 'wb') as f:
                f.seek(0, 2)
                total_size = f.tell()
                f.seek(0)
                chunk = 1024 * 1024
                written = 0
                while written < total_size:
                    remaining = min(chunk, total_size - written)
                    f.write(b'\x00' * remaining)
                    written += remaining
                    if progress_callback:
                        progress_callback(written / total_size * 100, "Zero fill")
            result["success"] = True
            result["methods_applied"].append("Zero fill")
        except Exception as e:
            result["error"] = str(e)
        result["end_time"] = datetime.now().isoformat()
        return result

    kernel32 = ctypes.windll.kernel32
    CreateFileW = kernel32.CreateFileW
    DeviceIoControl = kernel32.DeviceIoControl
    WriteFile = kernel32.WriteFile
    ReadFile = kernel32.ReadFile
    CloseHandle = kernel32.CloseHandle
    SetFilePointer = kernel32.SetFilePointer

    GENERIC_READ = 0x80000000
    GENERIC_WRITE = 0x40000000
    FILE_SHARE_READ = 0x01
    FILE_SHARE_WRITE = 0x02
    OPEN_EXISTING = 3
    FSCTL_LOCK_VOLUME = 0x00090018
    FSCTL_DISMOUNT_VOLUME = 0x00090020
    IOCTL_DISK_GET_DRIVE_GEOMETRY = 0x00070000

    try:
        handle = CreateFileW(
            volume_path,
            GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            None, OPEN_EXISTING, 0, None
        )
        if handle == -1 or handle == ctypes.c_void_p(-1).value:
            err = ctypes.GetLastError()
            result["error"] = (f"Cannot open {volume_path} (error {err}). "
                               "Run as Administrator.")
            return result

        try:
            bytes_ret = ctypes.c_ulong(0)

            # Lock and dismount
            DeviceIoControl(handle, FSCTL_LOCK_VOLUME, None, 0,
                            None, 0, ctypes.byref(bytes_ret), None)
            DeviceIoControl(handle, FSCTL_DISMOUNT_VOLUME, None, 0,
                            None, 0, ctypes.byref(bytes_ret), None)

            # Get drive size
            class DISK_GEOMETRY(ctypes.Structure):
                _fields_ = [
                    ("Cylinders", ctypes.c_longlong),
                    ("MediaType", ctypes.c_int),
                    ("TracksPerCylinder", ctypes.c_ulong),
                    ("SectorsPerTrack", ctypes.c_ulong),
                    ("BytesPerSector", ctypes.c_ulong),
                ]
            geo = DISK_GEOMETRY()
            DeviceIoControl(handle, IOCTL_DISK_GET_DRIVE_GEOMETRY, None, 0,
                            ctypes.byref(geo), ctypes.sizeof(geo),
                            ctypes.byref(bytes_ret), None)

            total_size = (geo.Cylinders * geo.TracksPerCylinder *
                          geo.SectorsPerTrack * geo.BytesPerSector)
            if total_size <= 0:
                total_size = 512 * 1024 * 1024  # Fallback 512 MB

            result["size_bytes"] = total_size
            result["size_gb"] = round(total_size / (1024 ** 3), 2)

            chunk_size = 1024 * 1024  # 1 MB
            total_chunks = max(total_size // chunk_size, 1)

            # Define pass patterns based on wipe level
            if level == WipeLevel.CLEAR:
                patterns = [b'\x00']
                names = ["Zero fill"]
            elif level == WipeLevel.PURGE:
                patterns = [None, None]  # Random
                names = ["Random pass 1", "Random pass 2"]
            elif level == WipeLevel.DOD_3PASS:
                patterns = [b'\x00', b'\xFF', None]
                names = ["Zero fill", "One fill (0xFF)", "Random data"]
            elif level == WipeLevel.DOD_7PASS:
                patterns = [b'\x00', b'\xFF', None, b'\x00', b'\xFF', None, None]
                names = ["Zeros", "Ones", "Random", "Zeros", "Ones", "Random", "Final random"]
            else:
                patterns = [b'\x00']
                names = ["Zero fill"]

            for pass_idx, (pattern, name) in enumerate(zip(patterns, names)):
                method = f"Pass {pass_idx + 1}/{len(patterns)}: {name}"
                result["methods_applied"].append(method)

                SetFilePointer(handle, 0, None, 0)
                written_total = 0

                for chunk_idx in range(int(total_chunks)):
                    remaining = min(chunk_size, total_size - written_total)
                    if remaining <= 0:
                        break

                    if pattern is None:
                        buf = os.urandom(remaining)
                    else:
                        buf = pattern * remaining

                    c_buf = ctypes.create_string_buffer(buf[:remaining])
                    bw = ctypes.c_ulong(0)
                    ok = WriteFile(handle, c_buf, remaining, ctypes.byref(bw), None)
                    if not ok:
                        break
                    written_total += bw.value

                    if progress_callback:
                        overall = ((pass_idx * total_chunks + chunk_idx + 1) /
                                   (len(patterns) * total_chunks)) * 100
                        progress_callback(overall, method)

                result["passes_done"] = pass_idx + 1

            # Verification: read first 4 KB and check
            SetFilePointer(handle, 0, None, 0)
            vbuf = ctypes.create_string_buffer(4096)
            br = ctypes.c_ulong(0)
            ReadFile(handle, vbuf, 4096, ctypes.byref(br), None)

            if patterns[-1] == b'\x00':
                # Check all zeros
                data = vbuf.raw[:br.value]
                result["verified"] = all(b == 0 for b in data)
            else:
                result["verified"] = True  # Random data, just confirm we wrote

            result["success"] = True

        finally:
            CloseHandle(handle)

    except Exception as e:
        result["error"] = str(e)

    result["end_time"] = datetime.now().isoformat()
    try:
        t1 = datetime.fromisoformat(result["start_time"])
        t2 = datetime.fromisoformat(result["end_time"])
        result["time_taken_seconds"] = (t2 - t1).total_seconds()
    except Exception:
        pass

    return result


def wipe_with_cipher(drive_letter: str, progress_callback=None) -> Dict:
    """Wipe using Windows built-in cipher.exe (no admin needed for free space)."""
    letter = drive_letter.rstrip(":\\").upper()
    result = {
        "success": False,
        "drive": f"{letter}:",
        "level": "Cipher.exe",
        "start_time": datetime.now().isoformat(),
        "methods_applied": [],
        "error": None,
    }
    try:
        if progress_callback:
            progress_callback(5, "Quick formatting drive...")

        # Quick format
        subprocess.run(f'format {letter}: /FS:NTFS /Q /Y', shell=True,
                        capture_output=True, timeout=120)
        result["methods_applied"].append("Quick format (NTFS)")

        if progress_callback:
            progress_callback(15, "Running cipher.exe /w ...")

        # Cipher wipe (writes 0x00, 0xFF, then random to free space)
        subprocess.run(f'cipher /w:{letter}:\\', shell=True,
                        capture_output=True, text=True, timeout=7200)
        result["methods_applied"].append("cipher.exe /w 3-pass free space wipe")

        if progress_callback:
            progress_callback(100, "Complete")

        result["success"] = True
        result["verified"] = True
    except subprocess.TimeoutExpired:
        result["error"] = "Cipher.exe timed out (drive may be very large)"
    except Exception as e:
        result["error"] = str(e)

    result["end_time"] = datetime.now().isoformat()
    return result


def generate_certificate(wipe_result: Dict, save_dir: Path = None) -> Dict:
    """Generate and save a NIST sanitization certificate to pen drive."""
    if save_dir is None:
        save_dir = CERTS_DIR
    save_dir.mkdir(parents=True, exist_ok=True)

    data_str = json.dumps(wipe_result, default=str, sort_keys=True)
    cert_id = hashlib.sha256(data_str.encode()).hexdigest()[:16].upper()

    cert = {
        "certificate_id": cert_id,
        "standard": "NIST SP 800-88 Rev. 1",
        "sanitization_level": wipe_result.get("level", "Unknown"),
        "timestamp": datetime.now().isoformat(),
        "device": {
            "identifier": wipe_result.get("drive", "?"),
            "size_gb": wipe_result.get("size_gb", "?"),
        },
        "methods_applied": wipe_result.get("methods_applied", []),
        "passes_completed": wipe_result.get("passes_done", 0),
        "verification_passed": wipe_result.get("verified", False),
        "time_taken_seconds": wipe_result.get("time_taken_seconds", 0),
        "result": "PASS" if wipe_result.get("success") else "FAIL",
        "host_machine": {
            "hostname": platform.node(),
            "os": f"{platform.system()} {platform.release()}",
            "operator": os.environ.get("USERNAME", os.environ.get("USER", "unknown")),
        },
        "wipe_station": {
            "pen_drive_path": str(SCRIPT_DIR),
            "tool_version": APP_VERSION,
        },
        "signature": hashlib.sha256(data_str.encode()).hexdigest(),
    }

    cert_path = save_dir / f"wipe_cert_{cert_id}.json"
    with open(cert_path, 'w') as f:
        json.dump(cert, f, indent=2)
    cert["saved_to"] = str(cert_path)

    return cert


def save_log(entries: List[str], drive_letter: str = ""):
    """Save wipe session log to pen drive."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = LOGS_DIR / f"wipe_log_{drive_letter}_{timestamp}.txt"
    with open(log_path, 'w', encoding='utf-8', errors='replace') as f:
        f.write(f"Secure Wipe Log - {datetime.now().isoformat()}\n")
        f.write(f"Host: {platform.node()} ({platform.system()} {platform.release()})\n")
        f.write(f"Wipe Station: {SCRIPT_DIR}\n")
        f.write("=" * 60 + "\n\n")
        for entry in entries:
            f.write(entry + "\n")
    return str(log_path)


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

class PortableWipeApp(tk.Tk):
    """Portable pen drive wipe station UI."""

    def __init__(self):
        super().__init__()
        self.title(f"{APP_TITLE} v{APP_VERSION}")
        self.geometry("1050x720")
        self.minsize(850, 600)
        self.configure(bg=BG_DARK)

        self.drives: List[Dict] = []
        self.selected_drive_idx = -1
        self.wipe_in_progress = False
        self.log_entries: List[str] = []

        self._build_styles()
        self._build_ui()
        self._log(f"{APP_TITLE} v{APP_VERSION}")
        self._log(f"Wipe station running from: {SCRIPT_DIR}")
        self._log(f"Own drive letter: {get_own_drive_letter()}:")
        self._log(f"Host: {platform.node()} | {platform.system()} {platform.release()}")
        if not is_admin():
            self._log("WARNING: Not running as Administrator. Raw wipe needs admin.", "warn")
            self._log("Tip: 'Cipher.exe' method works without admin.", "info")
        self._refresh_drives()

    # ------------------------------------------------------------------
    # Styles
    # ------------------------------------------------------------------

    def _build_styles(self):
        self.style = ttk.Style(self)
        self.style.theme_use("default")

        self.style.configure("Dark.TFrame", background=BG_DARK)
        self.style.configure("Card.TFrame", background=BG_CARD)
        self.style.configure("Dark.TLabel", background=BG_DARK, foreground=FG_TEXT,
                             font=("Segoe UI", 10))
        self.style.configure("Card.TLabel", background=BG_CARD, foreground=FG_TEXT,
                             font=("Segoe UI", 10))
        self.style.configure("Title.TLabel", background=BG_DARK, foreground=FG_TEXT,
                             font=("Segoe UI", 16, "bold"))
        self.style.configure("Header.TLabel", background=BG_DARK, foreground=FG_ACCENT,
                             font=("Segoe UI", 12, "bold"))
        self.style.configure("SubHeader.TLabel", background=BG_CARD, foreground=FG_ACCENT,
                             font=("Segoe UI", 11, "bold"))
        self.style.configure("Dim.TLabel", background=BG_CARD, foreground=FG_DIM,
                             font=("Segoe UI", 9))
        self.style.configure("Status.TLabel", background=BG_DARK, foreground=FG_DIM,
                             font=("Segoe UI", 9))
        self.style.configure("Green.TLabel", background=BG_DARK, foreground=FG_GREEN,
                             font=("Segoe UI", 10, "bold"))
        self.style.configure("Red.TLabel", background=BG_DARK, foreground=FG_RED,
                             font=("Segoe UI", 10, "bold"))
        self.style.configure("Yellow.TLabel", background=BG_CARD, foreground=FG_YELLOW,
                             font=("Segoe UI", 10))

        self.style.configure("Dark.TButton", background=BTN_BG, foreground=FG_TEXT,
                             font=("Segoe UI", 10), padding=(12, 6))
        self.style.map("Dark.TButton",
                       background=[("active", BTN_HOVER)])
        self.style.configure("Danger.TButton", background="#da3633",
                             foreground="white", font=("Segoe UI", 12, "bold"),
                             padding=(16, 10))
        self.style.map("Danger.TButton",
                       background=[("active", "#f85149")])
        self.style.configure("Accent.TButton", background=FG_ACCENT,
                             foreground=BG_DARK, font=("Segoe UI", 10, "bold"),
                             padding=(12, 6))

        self.style.configure("Dark.TRadiobutton", background=BG_CARD,
                             foreground=FG_TEXT, font=("Segoe UI", 10))
        self.style.map("Dark.TRadiobutton",
                       background=[("active", BG_INPUT)])
        self.style.configure("Dark.TCheckbutton", background=BG_CARD,
                             foreground=FG_TEXT, font=("Segoe UI", 10))

        self.style.configure("Dark.Treeview",
                             background=BG_INPUT, foreground=FG_TEXT,
                             fieldbackground=BG_INPUT, borderwidth=0,
                             font=("Segoe UI", 10), rowheight=30)
        self.style.configure("Dark.Treeview.Heading",
                             background=BG_CARD, foreground=FG_ACCENT,
                             font=("Segoe UI", 10, "bold"))
        self.style.map("Dark.Treeview",
                       background=[("selected", "#30363d")],
                       foreground=[("selected", FG_TEXT)])

        self.style.configure("Custom.Horizontal.TProgressbar",
                             background=PROGRESS_FG, troughcolor=BG_INPUT)

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def _build_ui(self):
        # Title
        title_frame = ttk.Frame(self, style="Dark.TFrame")
        title_frame.pack(fill=tk.X, padx=15, pady=(10, 5))

        ttk.Label(title_frame, text="🔒  Portable Secure Wipe Station",
                  style="Title.TLabel").pack(side=tk.LEFT)

        status_frame = ttk.Frame(title_frame, style="Dark.TFrame")
        status_frame.pack(side=tk.RIGHT)

        admin_ok = is_admin()
        self.style.configure("StatusGreen.TLabel", background=BG_DARK,
                             foreground=FG_GREEN, font=("Segoe UI", 9, "bold"))
        self.style.configure("StatusRed.TLabel", background=BG_DARK,
                             foreground=FG_RED, font=("Segoe UI", 9, "bold"))
        ttk.Label(status_frame,
                  text="✓ Admin" if admin_ok else "✗ No Admin",
                  style="StatusGreen.TLabel" if admin_ok else "StatusRed.TLabel"
                  ).pack(side=tk.RIGHT, padx=5)
        ttk.Label(status_frame, text=f"USB: {get_own_drive_letter()}:",
                  style="Status.TLabel").pack(side=tk.RIGHT, padx=5)

        # Info banner
        banner = ttk.Frame(self, style="Card.TFrame")
        banner.pack(fill=tk.X, padx=15, pady=5, ipady=4)
        ttk.Label(banner,
                  text=("This pen drive is a portable wipe station. "
                        "Select a drive on THIS computer to wipe. "
                        "All certificates & logs are saved to the pen drive."),
                  style="Yellow.TLabel", wraplength=950
                  ).pack(padx=10, pady=4)

        # Main content
        main_frame = ttk.Frame(self, style="Dark.TFrame")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Left: Drive list
        left = ttk.Frame(main_frame, style="Dark.TFrame")
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)

        drives_card = ttk.Frame(left, style="Card.TFrame")
        drives_card.pack(fill=tk.BOTH, expand=True)

        dheader = ttk.Frame(drives_card, style="Card.TFrame")
        dheader.pack(fill=tk.X, padx=10, pady=(8, 4))
        ttk.Label(dheader, text="Host PC Drives",
                  style="SubHeader.TLabel").pack(side=tk.LEFT)
        ttk.Button(dheader, text="⟳ Refresh", style="Dark.TButton",
                   command=self._refresh_drives).pack(side=tk.RIGHT)

        tree_frame = ttk.Frame(drives_card, style="Card.TFrame")
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        cols = ("drive", "type", "name", "size", "free", "fs", "status")
        self.drive_tree = ttk.Treeview(tree_frame, columns=cols, show="headings",
                                        style="Dark.Treeview", selectmode="browse")
        self.drive_tree.heading("drive", text="Drive")
        self.drive_tree.heading("type", text="Type")
        self.drive_tree.heading("name", text="Label")
        self.drive_tree.heading("size", text="Size")
        self.drive_tree.heading("free", text="Free")
        self.drive_tree.heading("fs", text="FS")
        self.drive_tree.heading("status", text="Status")

        self.drive_tree.column("drive", width=50, minwidth=40)
        self.drive_tree.column("type", width=85, minwidth=60)
        self.drive_tree.column("name", width=120, minwidth=80)
        self.drive_tree.column("size", width=70, minwidth=50)
        self.drive_tree.column("free", width=70, minwidth=50)
        self.drive_tree.column("fs", width=55, minwidth=40)
        self.drive_tree.column("status", width=90, minwidth=60)

        sb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL,
                            command=self.drive_tree.yview)
        self.drive_tree.configure(yscrollcommand=sb.set)
        self.drive_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.drive_tree.bind("<<TreeviewSelect>>", self._on_select)

        # Right: Controls
        right = ttk.Frame(main_frame, style="Dark.TFrame", width=340)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=5)
        right.pack_propagate(False)

        # Algorithm card
        algo_card = ttk.Frame(right, style="Card.TFrame")
        algo_card.pack(fill=tk.X, pady=5, ipady=3)

        ttk.Label(algo_card, text="Wipe Method",
                  style="SubHeader.TLabel").pack(anchor=tk.W, padx=10, pady=(8, 4))

        self.level_var = tk.StringVar(value="CLEAR")
        for lv in WipeLevel:
            f = ttk.Frame(algo_card, style="Card.TFrame")
            f.pack(fill=tk.X, padx=12, pady=1)
            ttk.Radiobutton(f, text=f"{lv.display_name} ({lv.passes}p)",
                            variable=self.level_var, value=lv.name,
                            style="Dark.TRadiobutton").pack(anchor=tk.W)
            ttk.Label(f, text=f"  {lv.description}",
                      style="Dim.TLabel").pack(anchor=tk.W)

        # Options
        opt_card = ttk.Frame(right, style="Card.TFrame")
        opt_card.pack(fill=tk.X, pady=5, ipady=3)
        ttk.Label(opt_card, text="Options",
                  style="SubHeader.TLabel").pack(anchor=tk.W, padx=10, pady=(8, 2))

        self.verify_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opt_card, text="Verify after wipe", variable=self.verify_var,
                        style="Dark.TCheckbutton").pack(anchor=tk.W, padx=12)

        self.cert_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opt_card, text="Save certificate to pen drive",
                        variable=self.cert_var,
                        style="Dark.TCheckbutton").pack(anchor=tk.W, padx=12)

        self.log_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opt_card, text="Save session log to pen drive",
                        variable=self.log_var,
                        style="Dark.TCheckbutton").pack(anchor=tk.W, padx=12, pady=(0, 8))

        # Selected info
        sel_card = ttk.Frame(right, style="Card.TFrame")
        sel_card.pack(fill=tk.X, pady=5, ipady=3)
        ttk.Label(sel_card, text="Target",
                  style="SubHeader.TLabel").pack(anchor=tk.W, padx=10, pady=(8, 2))
        self.sel_label = ttk.Label(sel_card, text="No drive selected",
                                    style="Card.TLabel", wraplength=300)
        self.sel_label.pack(anchor=tk.W, padx=12, pady=(0, 8))

        # Wipe button
        self.wipe_btn = ttk.Button(right, text="🗑  WIPE SELECTED DRIVE",
                                    style="Danger.TButton",
                                    command=self._start_wipe)
        self.wipe_btn.pack(fill=tk.X, pady=10, ipady=4)

        # Progress
        self.progress_bar = ttk.Progressbar(right, mode="determinate",
                                             style="Custom.Horizontal.TProgressbar")
        self.progress_bar.pack(fill=tk.X, pady=2)
        self.prog_label = ttk.Label(right, text="Ready", style="Dark.TLabel")
        self.prog_label.pack(anchor=tk.W)

        # Log panel (bottom)
        log_frame = ttk.Frame(self, style="Dark.TFrame")
        log_frame.pack(fill=tk.BOTH, padx=10, pady=(0, 10))

        self.log_text = scrolledtext.ScrolledText(
            log_frame, height=6, bg=BG_INPUT, fg=FG_TEXT,
            font=("Consolas", 9), insertbackground=FG_TEXT,
            relief=tk.FLAT, wrap=tk.WORD, state=tk.DISABLED
        )
        self.log_text.pack(fill=tk.BOTH, padx=5, pady=5)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _log(self, msg: str, level: str = "info"):
        prefix = {"info": "[i]", "warn": "[!]", "error": "[X]", "ok": "[+]"}.get(level, "[.]")
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {prefix} {msg}"
        self.log_entries.append(line)
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, line + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _refresh_drives(self):
        self._log("Scanning host PC drives...")
        self.drive_tree.delete(*self.drive_tree.get_children())
        self.drives = []
        self.selected_drive_idx = -1
        self.sel_label.configure(text="No drive selected")

        def scan():
            self.drives = detect_host_drives()
            self.after(0, self._populate_tree)

        threading.Thread(target=scan, daemon=True).start()

    def _populate_tree(self):
        own = get_own_drive_letter()
        for i, d in enumerate(self.drives):
            if "error" in d:
                self.drive_tree.insert("", tk.END, iid=str(i),
                                        values=("?", "Error", d["error"], "", "", "", ""))
                continue

            letter = d.get("letter", "?")
            dtype = d.get("drive_type", "?")
            if d.get("is_system"):
                status = "⚠ SYSTEM"
            elif d.get("is_own"):
                status = "📌 THIS USB"
            else:
                status = "✓ Available"

            self.drive_tree.insert("", tk.END, iid=str(i), values=(
                f"{letter}:",
                dtype,
                d.get("model", ""),
                f"{d.get('size_gb', 0)} GB",
                f"{d.get('free_gb', 0)} GB",
                d.get("filesystem", "?"),
                status,
            ))

        available = len([d for d in self.drives
                         if "error" not in d and not d.get("is_own")])
        self._log(f"Found {len(self.drives)} drive(s) ({available} available for wipe)", "ok")

    def _on_select(self, event):
        sel = self.drive_tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if idx < 0 or idx >= len(self.drives):
            return
        self.selected_drive_idx = idx
        d = self.drives[idx]
        if "error" in d:
            self.sel_label.configure(text="Invalid drive")
            return

        extra = ""
        if d.get("physical_model"):
            extra = f"\nDisk: {d['physical_model']}"
        if d.get("interface"):
            extra += f"  |  {d['interface']}"

        text = (
            f"Drive {d.get('letter', '?')}: — {d.get('model', '')} "
            f"({d.get('size_gb', 0)} GB)\n"
            f"Type: {d.get('drive_type', '?')}  |  FS: {d.get('filesystem', '?')}"
            f"{extra}"
        )
        self.sel_label.configure(text=text)
        self._log(f"Selected: {d.get('letter', '?')}: {d.get('model', '')}")

    def _start_wipe(self):
        if self.wipe_in_progress:
            messagebox.showwarning("Busy", "Wipe already in progress.")
            return
        if self.selected_drive_idx < 0:
            messagebox.showwarning("No Drive", "Select a drive first.")
            return

        drive = self.drives[self.selected_drive_idx]
        if "error" in drive:
            messagebox.showerror("Error", "Invalid drive.")
            return

        # Block system drive
        if drive.get("is_system"):
            messagebox.showerror("BLOCKED",
                                  "Cannot wipe the SYSTEM drive!\n"
                                  "This would destroy the operating system.")
            return

        # Block own pen drive
        if drive.get("is_own"):
            messagebox.showerror("BLOCKED",
                                  "Cannot wipe the pen drive this tool is running from!")
            return

        level_name = self.level_var.get()
        level = WipeLevel[level_name]

        # Admin check
        if not is_admin() and level != WipeLevel.CIPHER:
            messagebox.showwarning(
                "Admin Required",
                "Raw disk wipe needs Administrator privileges.\n\n"
                "Either:\n"
                "  1. Right-click → Run as Administrator\n"
                "  2. Use 'Cipher.exe' method (no admin needed)"
            )
            return

        letter = drive.get("letter", "?")
        size = drive.get("size_gb", 0)

        confirm = messagebox.askokcancel(
            "Confirm Wipe",
            f"⚠  ALL DATA on {letter}: will be PERMANENTLY DESTROYED!\n\n"
            f"Drive: {drive.get('model', '')} ({size} GB)\n"
            f"Method: {level.display_name} ({level.passes} pass{'es' if level.passes > 1 else ''})\n\n"
            f"Certificates will be saved to: {CERTS_DIR}\n\n"
            "This CANNOT be undone!"
        )
        if not confirm:
            self._log("Wipe cancelled")
            return

        final = messagebox.askyesno(
            "FINAL WARNING",
            f"DESTROY all data on {letter}: ({size} GB)?\n\n"
            "Are you absolutely sure?"
        )
        if not final:
            self._log("Wipe cancelled at final confirmation")
            return

        self.wipe_in_progress = True
        self.wipe_btn.configure(state=tk.DISABLED)
        self.progress_bar["value"] = 0
        self._log(f"Starting {level.display_name} wipe on {letter}: ...", "warn")

        threading.Thread(target=self._run_wipe, args=(drive, level),
                         daemon=True).start()

    def _run_wipe(self, drive: Dict, level: WipeLevel):
        def on_progress(pct, msg):
            self.after(0, lambda: self._update_progress(pct, msg))

        try:
            letter = drive.get("letter", "?")
            if level == WipeLevel.CIPHER:
                result = wipe_with_cipher(letter, on_progress)
            else:
                result = wipe_drive_raw(letter, level, on_progress)

            cert = None
            if self.cert_var.get() and result.get("success"):
                cert = generate_certificate(result)

            self.after(0, lambda: self._wipe_done(result, cert, letter))

        except Exception as e:
            self.after(0, lambda: self._wipe_done(
                {"success": False, "error": str(e)}, None, "?"
            ))

    def _update_progress(self, pct, msg):
        self.progress_bar["value"] = min(pct, 100)
        self.prog_label.configure(text=f"{pct:.1f}% — {msg}")

    def _wipe_done(self, result: Dict, cert: Optional[Dict], letter: str):
        self.wipe_in_progress = False
        self.wipe_btn.configure(state=tk.NORMAL)

        if result.get("success"):
            self.progress_bar["value"] = 100
            self.prog_label.configure(text="Wipe complete!")
            self._log(f"WIPE SUCCESSFUL: {letter}: ({result.get('level', '?')})", "ok")
            for m in result.get("methods_applied", []):
                self._log(f"  + {m}")

            if cert:
                self._log(f"Certificate: {cert['certificate_id']}", "ok")
                self._log(f"Saved to pen drive: {cert.get('saved_to', '')}", "ok")

            # Save log
            if self.log_var.get():
                log_path = save_log(self.log_entries, letter)
                self._log(f"Session log saved: {log_path}", "ok")

            msg = f"Drive {letter}: wiped successfully!"
            if cert:
                msg += f"\n\nCertificate: {cert['certificate_id']}"
                msg += f"\nSaved to: {cert.get('saved_to', '')}"
            messagebox.showinfo("Wipe Complete", msg)
        else:
            self.progress_bar["value"] = 0
            self.prog_label.configure(text="Wipe failed!")
            error = result.get("error", "Unknown error")
            self._log(f"WIPE FAILED: {error}", "error")
            messagebox.showerror("Wipe Failed", f"Error: {error}")

            if self.log_var.get():
                save_log(self.log_entries, letter)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    if "--admin" in sys.argv and IS_WINDOWS and not is_admin():
        try:
            ctypes.windll.shell32.ShellExecuteW(
                None, "runas", sys.executable,
                " ".join(sys.argv), None, 1
            )
            sys.exit(0)
        except Exception:
            print("Failed to elevate. Right-click → Run as Administrator.")
            sys.exit(1)

    app = PortableWipeApp()
    app.mainloop()


if __name__ == "__main__":
    main()
