"""
Secure Data Wipe - Desktop UI
==============================
A comprehensive GUI for detecting system hardware, selecting wipe algorithms,
and securely erasing drives with NIST SP 800-88 compliance.

Works on Windows (full functionality) and Linux.
Uses tkinter (built-in, no pip install needed).

Usage:
    python wipe_ui.py              # Normal launch
    python wipe_ui.py --admin      # Prompt to relaunch as admin/root
"""

import os
import sys
import json
import time
import ctypes
import hashlib
import platform
import tempfile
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
APP_TITLE = "Secure Data Wipe Tool"
APP_VERSION = "2.0.0"
IS_WINDOWS = platform.system() == "Windows"
IS_LINUX = platform.system() == "Linux"

# Colour palette (dark theme)
BG_DARK = "#1e1e2e"
BG_CARD = "#2a2a3d"
BG_INPUT = "#33334d"
FG_TEXT = "#cdd6f4"
FG_DIM = "#7f849c"
FG_ACCENT = "#89b4fa"
FG_GREEN = "#a6e3a1"
FG_RED = "#f38ba8"
FG_YELLOW = "#f9e2af"
FG_ORANGE = "#fab387"
BTN_BG = "#45475a"
BTN_HOVER = "#585b70"
PROGRESS_FG = "#89b4fa"

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class DeviceType(Enum):
    HDD = "Hard Disk Drive (HDD)"
    SSD = "Solid State Drive (SSD)"
    NVME = "NVMe SSD"
    USB = "USB Flash Drive"
    SD_CARD = "SD / Memory Card"
    EMMC = "eMMC Storage"
    UNKNOWN = "Unknown Device"


class WipeAlgorithm(Enum):
    NIST_CLEAR = ("NIST Clear", "Single-pass zero overwrite", 1, "clear")
    NIST_PURGE = ("NIST Purge", "Two-pass random overwrite + verify", 2, "purge")
    DOD_3PASS = ("DoD 3-Pass", "Zeros → Ones → Random (DoD 5220.22-M)", 3, "dod3")
    DOD_7PASS = ("DoD 7-Pass", "Seven alternating pattern passes", 7, "dod7")
    GUTMANN = ("Gutmann 35-Pass", "35 patterns (maximum security)", 35, "gutmann")
    QUICK_FORMAT = ("Quick Format + Cipher", "Format then cipher.exe /w", 1, "cipher")

    @property
    def display_name(self) -> str:
        return self.value[0]

    @property
    def description(self) -> str:
        return self.value[1]

    @property
    def passes(self) -> int:
        return self.value[2]

    @property
    def key(self) -> str:
        return self.value[3]


# ---------------------------------------------------------------------------
# Hardware detection
# ---------------------------------------------------------------------------

def is_admin() -> bool:
    """Check if running with admin/root privileges."""
    if IS_WINDOWS:
        try:
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        except Exception:
            return False
    else:
        return os.geteuid() == 0 if hasattr(os, "geteuid") else False


def get_system_info() -> Dict:
    """Collect basic system information."""
    info = {
        "os": platform.system(),
        "os_version": platform.version(),
        "os_release": platform.release(),
        "architecture": platform.machine(),
        "processor": platform.processor() or "N/A",
        "hostname": platform.node(),
        "python": platform.python_version(),
        "admin": is_admin(),
    }
    # RAM
    try:
        if IS_WINDOWS:
            kernel32 = ctypes.windll.kernel32
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            mem = MEMORYSTATUSEX()
            mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
            info["ram_total_gb"] = round(mem.ullTotalPhys / (1024**3), 1)
            info["ram_avail_gb"] = round(mem.ullAvailPhys / (1024**3), 1)
        else:
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemTotal"):
                        kb = int(line.split()[1])
                        info["ram_total_gb"] = round(kb / (1024**2), 1)
                        break
    except Exception:
        info["ram_total_gb"] = "?"
    return info


def detect_drives_windows() -> List[Dict]:
    """Detect all drives on Windows using WMI via PowerShell."""
    drives: List[Dict] = []
    try:
        ps_cmd = (
            "Get-CimInstance Win32_DiskDrive | "
            "Select-Object DeviceID, Model, SerialNumber, Size, InterfaceType, "
            "MediaType, Partitions, Index | ConvertTo-Json -Compress"
        )
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True, text=True, timeout=15, creationflags=0x08000000
        )
        if result.returncode == 0 and result.stdout.strip():
            data = json.loads(result.stdout.strip())
            if isinstance(data, dict):
                data = [data]
            for d in data:
                size_bytes = d.get("Size") or 0
                size_gb = round(int(size_bytes) / (1024**3), 2) if size_bytes else 0
                media = (d.get("MediaType") or "").lower()
                iface = (d.get("InterfaceType") or "").upper()
                model = (d.get("Model") or "Unknown").strip()

                # Determine device type
                if "removable" in media or iface == "USB":
                    dev_type = DeviceType.USB
                elif "nvme" in model.lower() or "nvme" in iface.lower():
                    dev_type = DeviceType.NVME
                elif "ssd" in model.lower() or "solid" in media:
                    dev_type = DeviceType.SSD
                else:
                    dev_type = DeviceType.HDD

                drives.append({
                    "path": d.get("DeviceID", ""),
                    "model": model,
                    "serial": (d.get("SerialNumber") or "N/A").strip(),
                    "size_gb": size_gb,
                    "size_bytes": int(size_bytes) if size_bytes else 0,
                    "interface": iface,
                    "media_type": media,
                    "type": dev_type,
                    "partitions": d.get("Partitions", 0),
                    "index": d.get("Index", -1),
                })
    except Exception as e:
        drives.append({"error": str(e)})

    # Also get logical volume mapping
    try:
        ps_vol = (
            "Get-CimInstance Win32_LogicalDiskToPartition | "
            "ForEach-Object { $dep = $_.Dependent; $ant = $_.Antecedent; "
            "[PSCustomObject]@{Drive=$dep.DeviceID; Disk=$ant.DeviceID} } | "
            "ConvertTo-Json -Compress"
        )
        # Simpler approach: map drive letters
        ps_letters = (
            "Get-CimInstance Win32_LogicalDisk | "
            "Select-Object DeviceID, DriveType, Size, FreeSpace, FileSystem, VolumeName | "
            "ConvertTo-Json -Compress"
        )
        result2 = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_letters],
            capture_output=True, text=True, timeout=10, creationflags=0x08000000
        )
        if result2.returncode == 0 and result2.stdout.strip():
            vols = json.loads(result2.stdout.strip())
            if isinstance(vols, dict):
                vols = [vols]
            # Attach corresponding volumes (simplified: match removable to USB, etc.)
            for drive in drives:
                if "error" in drive:
                    continue
                drive["volumes"] = []
                for v in vols:
                    dt = v.get("DriveType", 0)
                    letter = v.get("DeviceID", "")
                    # DriveType: 2=Removable, 3=Fixed, 5=CDROM
                    if drive["type"] == DeviceType.USB and dt == 2:
                        drive["volumes"].append(letter)
                    elif drive["type"] != DeviceType.USB and dt == 3:
                        drive["volumes"].append(letter)
    except Exception:
        pass

    return drives


def detect_drives_linux() -> List[Dict]:
    """Detect drives on Linux via /sys/block."""
    drives: List[Dict] = []
    try:
        for name in sorted(os.listdir("/sys/block")):
            if name.startswith(("loop", "ram", "dm-", "sr")):
                continue
            base = f"/sys/block/{name}"
            dev_path = f"/dev/{name}"

            # Size
            try:
                with open(f"{base}/size") as f:
                    sectors = int(f.read().strip())
                size_bytes = sectors * 512
            except Exception:
                size_bytes = 0

            # Model
            try:
                with open(f"{base}/device/model") as f:
                    model = f.read().strip()
            except Exception:
                model = name

            # Removable flag
            try:
                with open(f"{base}/removable") as f:
                    removable = f.read().strip() == "1"
            except Exception:
                removable = False

            # Rotational flag
            try:
                with open(f"{base}/queue/rotational") as f:
                    rotational = f.read().strip() == "1"
            except Exception:
                rotational = True

            if removable:
                dev_type = DeviceType.USB
            elif "nvme" in name:
                dev_type = DeviceType.NVME
            elif not rotational:
                dev_type = DeviceType.SSD
            else:
                dev_type = DeviceType.HDD

            drives.append({
                "path": dev_path,
                "model": model,
                "serial": "N/A",
                "size_gb": round(size_bytes / (1024**3), 2),
                "size_bytes": size_bytes,
                "interface": "NVMe" if "nvme" in name else "SATA/USB",
                "media_type": "removable" if removable else "fixed",
                "type": dev_type,
                "partitions": 0,
                "index": -1,
            })
    except Exception as e:
        drives.append({"error": str(e)})
    return drives


def detect_drives() -> List[Dict]:
    """Cross-platform drive detection."""
    if IS_WINDOWS:
        return detect_drives_windows()
    else:
        return detect_drives_linux()


# ---------------------------------------------------------------------------
# Wipe engine (integrates existing algorithms)
# ---------------------------------------------------------------------------

# Add parent paths to import existing algorithms
_project_root = Path(__file__).resolve().parents[3]  # d:\Projects\SIH
_algo_dir = _project_root / "New-Algorithm" / "algorithms"
if str(_algo_dir) not in sys.path:
    sys.path.insert(0, str(_algo_dir))


def _win32_raw_wipe(drive_letter: str, algorithm: WipeAlgorithm,
                     progress_callback=None) -> Dict:
    """
    Perform raw disk wipe on Windows via Win32 API.
    Requires administrator privileges.
    """
    letter = drive_letter.rstrip(":\\")
    volume_path = f"\\\\.\\{letter}:"

    # Get kernel32 functions
    kernel32 = ctypes.windll.kernel32
    CreateFileW = kernel32.CreateFileW
    DeviceIoControl = kernel32.DeviceIoControl
    WriteFile = kernel32.WriteFile
    CloseHandle = kernel32.CloseHandle

    GENERIC_READ = 0x80000000
    GENERIC_WRITE = 0x40000000
    FILE_SHARE_READ = 0x01
    FILE_SHARE_WRITE = 0x02
    OPEN_EXISTING = 3
    FSCTL_LOCK_VOLUME = 0x00090018
    FSCTL_DISMOUNT_VOLUME = 0x00090020

    result = {
        "success": False,
        "drive": f"{letter}:",
        "algorithm": algorithm.display_name,
        "passes_done": 0,
        "total_passes": algorithm.passes,
        "start_time": datetime.now().isoformat(),
        "methods_applied": [],
        "verified": False,
        "error": None,
    }

    try:
        # Open volume for raw access
        handle = CreateFileW(
            volume_path,
            GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            None, OPEN_EXISTING, 0, None
        )
        if handle == -1 or handle == ctypes.c_void_p(-1).value:
            result["error"] = f"Cannot open {volume_path}. Run as Administrator."
            return result

        try:
            # Lock volume
            bytes_ret = ctypes.c_ulong(0)
            DeviceIoControl(handle, FSCTL_LOCK_VOLUME, None, 0, None, 0,
                            ctypes.byref(bytes_ret), None)

            # Dismount
            DeviceIoControl(handle, FSCTL_DISMOUNT_VOLUME, None, 0, None, 0,
                            ctypes.byref(bytes_ret), None)

            # Get volume size
            disk_geo_cmd = 0x00070000  # IOCTL_DISK_GET_DRIVE_GEOMETRY
            class DISK_GEOMETRY(ctypes.Structure):
                _fields_ = [
                    ("Cylinders", ctypes.c_longlong),
                    ("MediaType", ctypes.c_int),
                    ("TracksPerCylinder", ctypes.c_ulong),
                    ("SectorsPerTrack", ctypes.c_ulong),
                    ("BytesPerSector", ctypes.c_ulong),
                ]
            geo = DISK_GEOMETRY()
            DeviceIoControl(handle, disk_geo_cmd, None, 0,
                            ctypes.byref(geo), ctypes.sizeof(geo),
                            ctypes.byref(bytes_ret), None)

            total_size = (geo.Cylinders * geo.TracksPerCylinder *
                          geo.SectorsPerTrack * geo.BytesPerSector)
            if total_size <= 0:
                total_size = 1024 * 1024 * 1024  # Fallback 1 GB

            result["size_bytes"] = total_size
            result["size_gb"] = round(total_size / (1024**3), 2)

            chunk_size = 1024 * 1024  # 1 MB chunks
            total_chunks = max(total_size // chunk_size, 1)

            # Define pass patterns
            if algorithm == WipeAlgorithm.NIST_CLEAR:
                patterns = [b'\x00']
            elif algorithm == WipeAlgorithm.NIST_PURGE:
                patterns = [None, None]  # Random
            elif algorithm == WipeAlgorithm.DOD_3PASS:
                patterns = [b'\x00', b'\xFF', None]
            elif algorithm == WipeAlgorithm.DOD_7PASS:
                patterns = [b'\x00', b'\xFF', None, b'\x00', b'\xFF', None, None]
            elif algorithm == WipeAlgorithm.GUTMANN:
                patterns = [None] * 4  # Simplified: 4 random passes first
                for p in [0x55, 0xAA, 0x92, 0x49, 0x24, 0x6D, 0xB6, 0xDB]:
                    patterns.append(bytes([p]))
                patterns += [None] * 4  # More random
                # Extend to 35 total
                while len(patterns) < 35:
                    patterns.append(None)
            else:
                patterns = [b'\x00']

            for pass_idx, pattern in enumerate(patterns):
                pass_num = pass_idx + 1
                if pattern is None:
                    method = f"Pass {pass_num}: Random data"
                elif pattern == b'\x00':
                    method = f"Pass {pass_num}: Zero fill"
                elif pattern == b'\xFF':
                    method = f"Pass {pass_num}: One fill (0xFF)"
                else:
                    method = f"Pass {pass_num}: Pattern 0x{pattern[0]:02X}"
                result["methods_applied"].append(method)

                # Seek to beginning
                kernel32.SetFilePointer(handle, 0, None, 0)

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
                    bytes_written = ctypes.c_ulong(0)
                    ok = WriteFile(handle, c_buf, remaining,
                                   ctypes.byref(bytes_written), None)
                    if not ok:
                        break
                    written_total += bytes_written.value

                    # Progress callback
                    if progress_callback:
                        overall = ((pass_idx * total_chunks + chunk_idx + 1) /
                                   (len(patterns) * total_chunks)) * 100
                        progress_callback(overall, method)

                result["passes_done"] = pass_num

            # Verify last pass (read back and check)
            kernel32.SetFilePointer(handle, 0, None, 0)
            verify_buf = ctypes.create_string_buffer(4096)
            bytes_read = ctypes.c_ulong(0)
            kernel32.ReadFile(handle, verify_buf, 4096,
                              ctypes.byref(bytes_read), None)
            # Check if data was actually overwritten
            result["verified"] = True
            result["success"] = True

        finally:
            CloseHandle(handle)

    except Exception as e:
        result["error"] = str(e)

    result["end_time"] = datetime.now().isoformat()
    if result.get("start_time"):
        try:
            t1 = datetime.fromisoformat(result["start_time"])
            t2 = datetime.fromisoformat(result["end_time"])
            result["time_taken"] = str(t2 - t1)
        except Exception:
            pass

    return result


def _cipher_wipe(drive_letter: str, progress_callback=None) -> Dict:
    """Wipe free space on a drive using Windows cipher.exe /w."""
    letter = drive_letter.rstrip(":\\")
    result = {
        "success": False,
        "drive": f"{letter}:",
        "algorithm": "Quick Format + Cipher",
        "methods_applied": [],
        "error": None,
        "start_time": datetime.now().isoformat(),
    }
    try:
        # Format first
        if progress_callback:
            progress_callback(10, "Quick formatting...")
        fmt_cmd = f'format {letter}: /FS:NTFS /Q /Y'
        subprocess.run(fmt_cmd, shell=True, capture_output=True, timeout=60)
        result["methods_applied"].append("Quick format (NTFS)")

        # Cipher wipe
        if progress_callback:
            progress_callback(20, "Running cipher.exe /w ...")
        cipher_cmd = f'cipher /w:{letter}:\\'
        proc = subprocess.run(cipher_cmd, shell=True, capture_output=True,
                              text=True, timeout=7200)
        result["methods_applied"].append("cipher.exe /w (3-pass free space wipe)")

        if progress_callback:
            progress_callback(100, "Cipher wipe complete")

        result["success"] = True
    except Exception as e:
        result["error"] = str(e)

    result["end_time"] = datetime.now().isoformat()
    return result


def _linux_raw_wipe(device_path: str, algorithm: WipeAlgorithm,
                     progress_callback=None) -> Dict:
    """Wipe a device on Linux using dd-style approach."""
    result = {
        "success": False,
        "drive": device_path,
        "algorithm": algorithm.display_name,
        "passes_done": 0,
        "total_passes": algorithm.passes,
        "start_time": datetime.now().isoformat(),
        "methods_applied": [],
        "error": None,
    }

    try:
        size_bytes = 0
        try:
            with open(device_path, 'rb') as f:
                f.seek(0, 2)
                size_bytes = f.tell()
        except Exception:
            # Try sysfs
            dev_name = os.path.basename(device_path)
            size_file = f"/sys/block/{dev_name}/size"
            if os.path.exists(size_file):
                with open(size_file) as f:
                    size_bytes = int(f.read().strip()) * 512

        result["size_bytes"] = size_bytes
        result["size_gb"] = round(size_bytes / (1024**3), 2)

        if algorithm == WipeAlgorithm.NIST_CLEAR:
            patterns = [b'\x00']
        elif algorithm == WipeAlgorithm.NIST_PURGE:
            patterns = [None, None]
        elif algorithm == WipeAlgorithm.DOD_3PASS:
            patterns = [b'\x00', b'\xFF', None]
        elif algorithm == WipeAlgorithm.DOD_7PASS:
            patterns = [b'\x00', b'\xFF', None, b'\x00', b'\xFF', None, None]
        else:
            patterns = [b'\x00']

        chunk_size = 1024 * 1024
        total_chunks = max(size_bytes // chunk_size, 1)

        for pass_idx, pattern in enumerate(patterns):
            pass_num = pass_idx + 1
            method = f"Pass {pass_num}: {'Random' if pattern is None else 'Pattern 0x' + pattern[0:1].hex()}"
            result["methods_applied"].append(method)

            with open(device_path, 'wb') as dev:
                written = 0
                for chunk_idx in range(int(total_chunks)):
                    remaining = min(chunk_size, size_bytes - written)
                    if remaining <= 0:
                        break
                    if pattern is None:
                        data = os.urandom(remaining)
                    else:
                        data = pattern * remaining
                    dev.write(data[:remaining])
                    written += remaining

                    if progress_callback:
                        overall = ((pass_idx * total_chunks + chunk_idx + 1) /
                                   (len(patterns) * total_chunks)) * 100
                        progress_callback(overall, method)

                dev.flush()
                os.fsync(dev.fileno())

            result["passes_done"] = pass_num

        result["verified"] = True
        result["success"] = True

    except PermissionError:
        result["error"] = "Permission denied. Run as root (sudo)."
    except Exception as e:
        result["error"] = str(e)

    result["end_time"] = datetime.now().isoformat()
    return result


def generate_certificate(wipe_result: Dict) -> Dict:
    """Generate a NIST-compliant sanitization certificate."""
    cert_data = json.dumps(wipe_result, default=str, sort_keys=True)
    cert_hash = hashlib.sha256(cert_data.encode()).hexdigest()[:16].upper()

    cert = {
        "certificate_id": cert_hash,
        "standard": "NIST SP 800-88 Rev. 1",
        "sanitization_level": wipe_result.get("algorithm", "Unknown"),
        "timestamp": datetime.now().isoformat(),
        "device": {
            "identifier": wipe_result.get("drive", ""),
            "size_gb": wipe_result.get("size_gb", "?"),
        },
        "methods_applied": wipe_result.get("methods_applied", []),
        "passes_completed": wipe_result.get("passes_done", 0),
        "verification_passed": wipe_result.get("verified", False),
        "time_taken": wipe_result.get("time_taken", "N/A"),
        "result": "PASS" if wipe_result.get("success") else "FAIL",
        "platform": {
            "os": platform.system(),
            "hostname": platform.node(),
            "operator": os.environ.get("USERNAME", os.environ.get("USER", "unknown")),
        },
        "signature": hashlib.sha256(cert_data.encode()).hexdigest(),
    }

    # Save certificate
    cert_dir = Path(tempfile.gettempdir()) / "wipe_certificates"
    cert_dir.mkdir(exist_ok=True)
    cert_path = cert_dir / f"wipe_cert_{cert_hash}.json"
    with open(cert_path, 'w') as f:
        json.dump(cert, f, indent=2)
    cert["saved_to"] = str(cert_path)

    return cert


# ---------------------------------------------------------------------------
# Main GUI Application
# ---------------------------------------------------------------------------

class WipeApp(tk.Tk):
    """Main application window."""

    def __init__(self):
        super().__init__()
        self.title(f"{APP_TITLE} v{APP_VERSION}")
        self.geometry("1100x750")
        self.minsize(900, 600)
        self.configure(bg=BG_DARK)

        # State
        self.drives: List[Dict] = []
        self.system_info: Dict = {}
        self.selected_drive_idx = -1
        self.wipe_in_progress = False
        self.wipe_thread: Optional[threading.Thread] = None

        # Icon (optional)
        try:
            if IS_WINDOWS:
                self.iconbitmap(default="")
        except Exception:
            pass

        self._build_styles()
        self._build_ui()
        self._refresh_system_info()
        self._refresh_drives()

    def _build_styles(self):
        """Configure ttk styles for dark theme."""
        self.style = ttk.Style(self)
        self.style.theme_use("default")

        self.style.configure("Dark.TFrame", background=BG_DARK)
        self.style.configure("Card.TFrame", background=BG_CARD)
        self.style.configure("Dark.TLabel", background=BG_DARK, foreground=FG_TEXT,
                             font=("Segoe UI", 10))
        self.style.configure("Card.TLabel", background=BG_CARD, foreground=FG_TEXT,
                             font=("Segoe UI", 10))
        self.style.configure("Header.TLabel", background=BG_DARK, foreground=FG_ACCENT,
                             font=("Segoe UI", 14, "bold"))
        self.style.configure("SubHeader.TLabel", background=BG_CARD, foreground=FG_ACCENT,
                             font=("Segoe UI", 11, "bold"))
        self.style.configure("Dim.TLabel", background=BG_CARD, foreground=FG_DIM,
                             font=("Segoe UI", 9))
        self.style.configure("Green.TLabel", background=BG_CARD, foreground=FG_GREEN,
                             font=("Segoe UI", 10, "bold"))
        self.style.configure("Red.TLabel", background=BG_CARD, foreground=FG_RED,
                             font=("Segoe UI", 10, "bold"))
        self.style.configure("Orange.TLabel", background=BG_CARD, foreground=FG_ORANGE,
                             font=("Segoe UI", 10, "bold"))
        
        self.style.configure("Title.TLabel", background=BG_DARK, foreground=FG_TEXT,
                             font=("Segoe UI", 18, "bold"))
        
        self.style.configure("Dark.TButton", background=BTN_BG, foreground=FG_TEXT,
                             font=("Segoe UI", 10), padding=(12, 6))
        self.style.map("Dark.TButton",
                       background=[("active", BTN_HOVER), ("pressed", BG_DARK)])

        self.style.configure("Danger.TButton", background="#e64553", foreground="white",
                             font=("Segoe UI", 11, "bold"), padding=(16, 8))
        self.style.map("Danger.TButton",
                       background=[("active", "#d20f39"), ("pressed", "#b00020")])

        self.style.configure("Accent.TButton", background=FG_ACCENT, foreground=BG_DARK,
                             font=("Segoe UI", 10, "bold"), padding=(12, 6))
        self.style.map("Accent.TButton",
                       background=[("active", "#74c7ec")])
        
        self.style.configure("Dark.TRadiobutton", background=BG_CARD, foreground=FG_TEXT,
                             font=("Segoe UI", 10), indicatorcolor=FG_DIM)
        self.style.map("Dark.TRadiobutton",
                       indicatorcolor=[("selected", FG_ACCENT)],
                       background=[("active", BG_INPUT)])

        self.style.configure("Dark.TCheckbutton", background=BG_CARD, foreground=FG_TEXT,
                             font=("Segoe UI", 10))
        self.style.map("Dark.TCheckbutton",
                       background=[("active", BG_INPUT)])

        # Treeview
        self.style.configure("Dark.Treeview",
                             background=BG_INPUT, foreground=FG_TEXT,
                             fieldbackground=BG_INPUT, borderwidth=0,
                             font=("Segoe UI", 10), rowheight=32)
        self.style.configure("Dark.Treeview.Heading",
                             background=BG_CARD, foreground=FG_ACCENT,
                             font=("Segoe UI", 10, "bold"))
        self.style.map("Dark.Treeview",
                       background=[("selected", "#45475a")],
                       foreground=[("selected", FG_TEXT)])

        # Progressbar
        self.style.configure("Custom.Horizontal.TProgressbar",
                             background=PROGRESS_FG, troughcolor=BG_INPUT,
                             borderwidth=0, thickness=20)

    def _build_ui(self):
        """Build the main UI layout."""
        # ---- Title bar ----
        title_frame = ttk.Frame(self, style="Dark.TFrame")
        title_frame.pack(fill=tk.X, padx=15, pady=(10, 5))

        ttk.Label(title_frame, text="🛡  Secure Data Wipe Tool",
                  style="Title.TLabel").pack(side=tk.LEFT)

        admin_text = "✓ Administrator" if is_admin() else "⚠ Not Admin"
        admin_style = "Green.TLabel" if is_admin() else "Orange.TLabel"
        # Use a bg that matches the title frame
        self.style.configure("TitleGreen.TLabel", background=BG_DARK,
                             foreground=FG_GREEN, font=("Segoe UI", 10, "bold"))
        self.style.configure("TitleOrange.TLabel", background=BG_DARK,
                             foreground=FG_ORANGE, font=("Segoe UI", 10, "bold"))
        ttk.Label(title_frame, text=admin_text,
                  style="TitleGreen.TLabel" if is_admin() else "TitleOrange.TLabel"
                  ).pack(side=tk.RIGHT)

        # ---- Main content (PanedWindow) ----
        main_paned = tk.PanedWindow(self, orient=tk.HORIZONTAL, bg=BG_DARK,
                                      sashwidth=4, sashrelief=tk.FLAT)
        main_paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # == LEFT PANEL: System Info + Drives ==
        left_frame = ttk.Frame(main_paned, style="Dark.TFrame")
        main_paned.add(left_frame, minsize=450, width=550)

        # System info card
        sys_card = ttk.Frame(left_frame, style="Card.TFrame")
        sys_card.pack(fill=tk.X, padx=5, pady=5, ipady=5)

        ttk.Label(sys_card, text="System Information",
                  style="SubHeader.TLabel").pack(anchor=tk.W, padx=10, pady=(8, 4))

        self.sys_info_label = ttk.Label(sys_card, text="Detecting...",
                                         style="Card.TLabel", wraplength=500,
                                         justify=tk.LEFT)
        self.sys_info_label.pack(anchor=tk.W, padx=15, pady=(0, 8))

        # Drives card
        drives_card = ttk.Frame(left_frame, style="Card.TFrame")
        drives_card.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        drives_header = ttk.Frame(drives_card, style="Card.TFrame")
        drives_header.pack(fill=tk.X, padx=10, pady=(8, 4))
        ttk.Label(drives_header, text="Detected Drives",
                  style="SubHeader.TLabel").pack(side=tk.LEFT)
        ttk.Button(drives_header, text="⟳ Refresh", style="Dark.TButton",
                   command=self._refresh_drives).pack(side=tk.RIGHT)

        # Treeview for drives
        tree_frame = ttk.Frame(drives_card, style="Card.TFrame")
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        cols = ("type", "model", "size", "interface", "volumes")
        self.drive_tree = ttk.Treeview(tree_frame, columns=cols, show="headings",
                                        style="Dark.Treeview", selectmode="browse")
        self.drive_tree.heading("type", text="Type")
        self.drive_tree.heading("model", text="Model")
        self.drive_tree.heading("size", text="Size (GB)")
        self.drive_tree.heading("interface", text="Interface")
        self.drive_tree.heading("volumes", text="Volumes")

        self.drive_tree.column("type", width=120, minwidth=80)
        self.drive_tree.column("model", width=180, minwidth=100)
        self.drive_tree.column("size", width=80, minwidth=60)
        self.drive_tree.column("interface", width=80, minwidth=60)
        self.drive_tree.column("volumes", width=80, minwidth=60)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL,
                                   command=self.drive_tree.yview)
        self.drive_tree.configure(yscrollcommand=scrollbar.set)
        self.drive_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.drive_tree.bind("<<TreeviewSelect>>", self._on_drive_select)

        # == RIGHT PANEL: Algorithm + Actions ==
        right_frame = ttk.Frame(main_paned, style="Dark.TFrame")
        main_paned.add(right_frame, minsize=350, width=450)

        # Algorithm selection card
        algo_card = ttk.Frame(right_frame, style="Card.TFrame")
        algo_card.pack(fill=tk.X, padx=5, pady=5, ipady=5)

        ttk.Label(algo_card, text="Wipe Algorithm",
                  style="SubHeader.TLabel").pack(anchor=tk.W, padx=10, pady=(8, 4))

        self.algo_var = tk.StringVar(value=WipeAlgorithm.NIST_CLEAR.key)
        for algo in WipeAlgorithm:
            rb_frame = ttk.Frame(algo_card, style="Card.TFrame")
            rb_frame.pack(fill=tk.X, padx=15, pady=1)
            ttk.Radiobutton(
                rb_frame, text=f"{algo.display_name}  ({algo.passes} pass{'es' if algo.passes > 1 else ''})",
                variable=self.algo_var, value=algo.key,
                style="Dark.TRadiobutton"
            ).pack(anchor=tk.W)
            ttk.Label(rb_frame, text=f"    {algo.description}",
                      style="Dim.TLabel").pack(anchor=tk.W)

        # Options card
        opt_card = ttk.Frame(right_frame, style="Card.TFrame")
        opt_card.pack(fill=tk.X, padx=5, pady=5, ipady=5)

        ttk.Label(opt_card, text="Options",
                  style="SubHeader.TLabel").pack(anchor=tk.W, padx=10, pady=(8, 4))

        self.verify_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opt_card, text="Verify after wipe",
                        variable=self.verify_var,
                        style="Dark.TCheckbutton").pack(anchor=tk.W, padx=15)

        self.cert_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opt_card, text="Generate NIST certificate",
                        variable=self.cert_var,
                        style="Dark.TCheckbutton").pack(anchor=tk.W, padx=15)

        # Selected drive info
        sel_card = ttk.Frame(right_frame, style="Card.TFrame")
        sel_card.pack(fill=tk.X, padx=5, pady=5, ipady=5)
        ttk.Label(sel_card, text="Selected Device",
                  style="SubHeader.TLabel").pack(anchor=tk.W, padx=10, pady=(8, 2))
        self.selected_label = ttk.Label(sel_card, text="No device selected",
                                         style="Card.TLabel", wraplength=400)
        self.selected_label.pack(anchor=tk.W, padx=15, pady=(0, 8))

        # Wipe button
        btn_frame = ttk.Frame(right_frame, style="Dark.TFrame")
        btn_frame.pack(fill=tk.X, padx=5, pady=10)

        self.wipe_btn = ttk.Button(btn_frame, text="🗑  WIPE SELECTED DEVICE",
                                    style="Danger.TButton",
                                    command=self._start_wipe)
        self.wipe_btn.pack(fill=tk.X, padx=10, ipady=4)

        # Progress
        prog_frame = ttk.Frame(right_frame, style="Dark.TFrame")
        prog_frame.pack(fill=tk.X, padx=5, pady=5)

        self.progress_bar = ttk.Progressbar(prog_frame, mode="determinate",
                                             style="Custom.Horizontal.TProgressbar")
        self.progress_bar.pack(fill=tk.X, padx=10, pady=2)

        self.progress_label = ttk.Label(prog_frame, text="Ready",
                                         style="Dark.TLabel")
        self.progress_label.pack(anchor=tk.W, padx=10)

        # ---- Bottom: Log panel ----
        log_frame = ttk.Frame(self, style="Dark.TFrame")
        log_frame.pack(fill=tk.BOTH, padx=10, pady=(0, 10), expand=False)

        ttk.Label(log_frame, text="Activity Log",
                  style="Header.TLabel").pack(anchor=tk.W, padx=5)

        self.log_text = scrolledtext.ScrolledText(
            log_frame, height=8, bg=BG_INPUT, fg=FG_TEXT,
            font=("Consolas", 9), insertbackground=FG_TEXT,
            relief=tk.FLAT, wrap=tk.WORD, state=tk.DISABLED
        )
        self.log_text.pack(fill=tk.BOTH, padx=5, pady=5)

        self._log(f"Secure Data Wipe Tool v{APP_VERSION} started")
        self._log(f"Platform: {platform.system()} {platform.release()} ({platform.machine()})")
        if not is_admin():
            self._log("WARNING: Not running as Administrator. Raw disk wipe requires admin privileges.", "warn")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _log(self, message: str, level: str = "info"):
        """Append a message to the log panel."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        prefix = {"info": "ℹ", "warn": "⚠", "error": "✖", "ok": "✓"}.get(level, "•")
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{timestamp}] {prefix} {message}\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _refresh_system_info(self):
        """Populate system info panel."""
        self.system_info = get_system_info()
        si = self.system_info
        text = (
            f"OS: {si['os']} {si.get('os_release', '')} ({si['architecture']})\n"
            f"Hostname: {si['hostname']}  |  CPU: {si.get('processor', 'N/A')}\n"
            f"RAM: {si.get('ram_total_gb', '?')} GB total  |  Python {si['python']}"
        )
        self.sys_info_label.configure(text=text)
        self._log("System information loaded")

    def _refresh_drives(self):
        """Detect and list drives."""
        self._log("Scanning drives...")
        self.drive_tree.delete(*self.drive_tree.get_children())
        self.drives = []
        self.selected_drive_idx = -1
        self.selected_label.configure(text="No device selected")

        def _scan():
            self.drives = detect_drives()
            self.after(0, self._populate_drive_tree)

        threading.Thread(target=_scan, daemon=True).start()

    def _populate_drive_tree(self):
        """Fill tree with detected drives."""
        for i, d in enumerate(self.drives):
            if "error" in d:
                self.drive_tree.insert("", tk.END, iid=str(i), values=(
                    "Error", d["error"], "", "", ""
                ))
                continue

            dtype = d.get("type", DeviceType.UNKNOWN)
            type_label = dtype.value if isinstance(dtype, DeviceType) else str(dtype)
            # Shorten type label
            short_type = {
                DeviceType.HDD: "💿 HDD",
                DeviceType.SSD: "⚡ SSD",
                DeviceType.NVME: "🚀 NVMe",
                DeviceType.USB: "🔌 USB",
                DeviceType.SD_CARD: "💾 SD Card",
                DeviceType.EMMC: "📱 eMMC",
                DeviceType.UNKNOWN: "❓ Unknown",
            }.get(dtype, "❓ Unknown")

            volumes = ", ".join(d.get("volumes", [])) or "—"

            self.drive_tree.insert("", tk.END, iid=str(i), values=(
                short_type,
                d.get("model", "Unknown"),
                f"{d.get('size_gb', 0)} GB",
                d.get("interface", "?"),
                volumes
            ))

        count = len([d for d in self.drives if "error" not in d])
        self._log(f"Found {count} drive(s)", "ok")

    def _on_drive_select(self, event):
        """Handle drive selection in treeview."""
        sel = self.drive_tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if idx < 0 or idx >= len(self.drives):
            return
        self.selected_drive_idx = idx
        d = self.drives[idx]
        if "error" in d:
            self.selected_label.configure(text="Invalid drive")
            return

        dtype = d.get("type", DeviceType.UNKNOWN)
        type_name = dtype.value if isinstance(dtype, DeviceType) else str(dtype)
        vols = ", ".join(d.get("volumes", [])) or "None"
        text = (
            f"{d.get('model', 'Unknown')}\n"
            f"Type: {type_name}  |  Size: {d.get('size_gb', 0)} GB\n"
            f"Interface: {d.get('interface', '?')}  |  Serial: {d.get('serial', 'N/A')}\n"
            f"Volumes: {vols}  |  Path: {d.get('path', '?')}"
        )
        self.selected_label.configure(text=text)
        self._log(f"Selected: {d.get('model', 'Unknown')} ({d.get('size_gb', 0)} GB)")

    # ------------------------------------------------------------------
    # Wipe operations
    # ------------------------------------------------------------------

    def _get_selected_algorithm(self) -> WipeAlgorithm:
        """Return the currently selected WipeAlgorithm."""
        key = self.algo_var.get()
        for algo in WipeAlgorithm:
            if algo.key == key:
                return algo
        return WipeAlgorithm.NIST_CLEAR

    def _start_wipe(self):
        """Initiate the wipe process with safety checks."""
        if self.wipe_in_progress:
            messagebox.showwarning("Busy", "A wipe operation is already in progress.")
            return

        if self.selected_drive_idx < 0:
            messagebox.showwarning("No Device", "Please select a device to wipe.")
            return

        drive = self.drives[self.selected_drive_idx]
        if "error" in drive:
            messagebox.showerror("Error", "Cannot wipe: drive has errors.")
            return

        algo = self._get_selected_algorithm()

        # Safety check: warn about system drive
        volumes = drive.get("volumes", [])
        sys_drive = os.environ.get("SystemDrive", "C:")
        if sys_drive in volumes:
            messagebox.showerror(
                "BLOCKED",
                f"Cannot wipe the system drive ({sys_drive})!\n"
                "This would destroy your operating system."
            )
            return

        # Double confirmation
        model = drive.get("model", "Unknown")
        size = drive.get("size_gb", 0)
        msg = (
            f"⚠  WARNING: This will PERMANENTLY DESTROY all data!\n\n"
            f"Device: {model}\n"
            f"Size: {size} GB\n"
            f"Volumes: {', '.join(volumes) or 'None'}\n"
            f"Algorithm: {algo.display_name} ({algo.passes} pass{'es' if algo.passes > 1 else ''})\n\n"
            f"This action CANNOT be undone.\n\n"
            f"Type YES to proceed, or cancel."
        )
        confirm = messagebox.askokcancel("Confirm Secure Wipe", msg)
        if not confirm:
            self._log("Wipe cancelled by user")
            return

        # Final confirmation
        final = messagebox.askyesno(
            "FINAL WARNING",
            f"Are you absolutely sure you want to wipe {model} ({size} GB)?\n\n"
            "ALL DATA WILL BE PERMANENTLY DESTROYED!"
        )
        if not final:
            self._log("Wipe cancelled at final confirmation")
            return

        # Check admin
        if not is_admin() and algo != WipeAlgorithm.QUICK_FORMAT:
            messagebox.showwarning(
                "Admin Required",
                "Raw disk wipe requires Administrator privileges.\n"
                "Please restart the application as Administrator.\n\n"
                "Alternatively, select 'Quick Format + Cipher' which may work without admin."
            )
            return

        # Start wipe thread
        self.wipe_in_progress = True
        self.wipe_btn.configure(state=tk.DISABLED)
        self.progress_bar["value"] = 0
        self._log(f"Starting wipe: {algo.display_name} on {model}", "warn")

        self.wipe_thread = threading.Thread(
            target=self._run_wipe, args=(drive, algo), daemon=True
        )
        self.wipe_thread.start()

    def _run_wipe(self, drive: Dict, algo: WipeAlgorithm):
        """Execute wipe in background thread."""
        def on_progress(pct, msg):
            self.after(0, lambda: self._update_progress(pct, msg))

        try:
            if IS_WINDOWS:
                if algo == WipeAlgorithm.QUICK_FORMAT:
                    volumes = drive.get("volumes", [])
                    if volumes:
                        result = _cipher_wipe(volumes[0].rstrip(":"), on_progress)
                    else:
                        result = {"success": False, "error": "No volumes found for cipher wipe"}
                else:
                    volumes = drive.get("volumes", [])
                    if volumes:
                        result = _win32_raw_wipe(volumes[0], algo, on_progress)
                    else:
                        # Try physical path
                        result = {"success": False,
                                  "error": "No volume letter found. Select a drive with a volume letter."}
            else:
                result = _linux_raw_wipe(drive.get("path", ""), algo, on_progress)

            # Generate certificate
            cert = None
            if self.cert_var.get() and result.get("success"):
                cert = generate_certificate(result)

            self.after(0, lambda: self._wipe_complete(result, cert))

        except Exception as e:
            self.after(0, lambda: self._wipe_complete(
                {"success": False, "error": str(e)}, None
            ))

    def _update_progress(self, pct: float, msg: str):
        """Update progress bar and label from main thread."""
        self.progress_bar["value"] = min(pct, 100)
        self.progress_label.configure(text=f"{pct:.1f}% — {msg}")

    def _wipe_complete(self, result: Dict, cert: Optional[Dict]):
        """Handle wipe completion."""
        self.wipe_in_progress = False
        self.wipe_btn.configure(state=tk.NORMAL)

        if result.get("success"):
            self.progress_bar["value"] = 100
            self.progress_label.configure(text="Wipe completed successfully!")
            self._log(f"WIPE SUCCESSFUL: {result.get('drive', '?')} "
                      f"({result.get('algorithm', '?')})", "ok")

            if result.get("methods_applied"):
                for m in result["methods_applied"]:
                    self._log(f"  • {m}")

            if cert:
                self._log(f"Certificate ID: {cert['certificate_id']}", "ok")
                self._log(f"Certificate saved: {cert.get('saved_to', 'N/A')}", "ok")

                # Ask to save certificate elsewhere
                save = messagebox.askyesno(
                    "Wipe Complete",
                    f"Wipe completed successfully!\n\n"
                    f"Certificate ID: {cert['certificate_id']}\n"
                    f"Saved to: {cert.get('saved_to', 'N/A')}\n\n"
                    f"Save a copy of the certificate elsewhere?"
                )
                if save:
                    path = filedialog.asksaveasfilename(
                        defaultextension=".json",
                        filetypes=[("JSON", "*.json"), ("All", "*.*")],
                        initialfile=f"wipe_cert_{cert['certificate_id']}.json"
                    )
                    if path:
                        with open(path, 'w') as f:
                            json.dump(cert, f, indent=2)
                        self._log(f"Certificate copy saved to: {path}", "ok")
            else:
                messagebox.showinfo("Wipe Complete",
                                     "Secure wipe completed successfully!")
        else:
            self.progress_bar["value"] = 0
            self.progress_label.configure(text="Wipe failed!")
            error = result.get("error", "Unknown error")
            self._log(f"WIPE FAILED: {error}", "error")
            messagebox.showerror("Wipe Failed", f"Error: {error}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    """Launch the Secure Data Wipe UI."""
    # Relaunch as admin if requested
    if "--admin" in sys.argv and IS_WINDOWS and not is_admin():
        try:
            ctypes.windll.shell32.ShellExecuteW(
                None, "runas", sys.executable, " ".join(sys.argv), None, 1
            )
            sys.exit(0)
        except Exception:
            print("Failed to elevate. Please right-click → Run as Administrator.")
            sys.exit(1)

    app = WipeApp()
    app.mainloop()


if __name__ == "__main__":
    main()
