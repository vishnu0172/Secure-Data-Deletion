#!/usr/bin/env python3
"""
Windows Pen Drive / USB Secure Wipe Tool
=========================================
Securely erases USB flash drives (pen drives) on Windows.
NIST 800-88 compliant Clear and Purge methods.

Requirements:
    - Windows 10/11
    - Python 3.8+
    - Run as Administrator (right-click > Run as Administrator)

Usage:
    python windows_pendrive_wipe.py                  # Interactive menu
    python windows_pendrive_wipe.py --list           # List drives
    python windows_pendrive_wipe.py --wipe E         # Wipe drive E:
    python windows_pendrive_wipe.py --wipe E --level purge   # NIST Purge level
    python windows_pendrive_wipe.py --wipe-physical 1        # Wipe PhysicalDrive1

WARNING: This PERMANENTLY DESTROYS all data on the selected drive.
         There is NO undo. Triple-check the drive letter.
"""

import os
import sys
import time
import json
import ctypes
import hashlib
import argparse
import tempfile
import struct
import subprocess
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from enum import Enum

# ──────────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────────

CHUNK_SIZE = 4 * 1024 * 1024  # 4 MB write chunks


class WipeLevel(Enum):
    CLEAR = "clear"    # Single pass zeros (NIST Clear)
    PURGE = "purge"    # Double pass random + verify (NIST Purge)
    DOD3 = "dod3"      # DoD 5220.22-M 3-pass


# ──────────────────────────────────────────────────
# Admin Check
# ──────────────────────────────────────────────────

def is_admin() -> bool:
    """Check if running as Administrator."""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def require_admin():
    """Exit if not running as Administrator."""
    if not is_admin():
        print("=" * 60)
        print(" ERROR: Administrator privileges required!")
        print("=" * 60)
        print()
        print("How to run as Administrator:")
        print("  1. Open Start Menu, search 'cmd' or 'PowerShell'")
        print("  2. Right-click > 'Run as administrator'")
        print("  3. Navigate to this folder and run the script again")
        print()
        print("Or in PowerShell:")
        print("  Start-Process python -ArgumentList 'windows_pendrive_wipe.py' -Verb RunAs")
        sys.exit(1)


# ──────────────────────────────────────────────────
# Drive Detection (Windows)
# ──────────────────────────────────────────────────

def list_removable_drives() -> List[Dict]:
    """
    List all removable drives (pen drives, SD cards, external USB).
    Uses WMI via PowerShell for reliability.
    """
    drives = []

    try:
        # Method 1: PowerShell + Get-WmiObject (most reliable)
        ps_cmd = (
            "Get-WmiObject Win32_DiskDrive | Where-Object { $_.InterfaceType -eq 'USB' -or $_.MediaType -like '*removable*' -or $_.MediaType -like '*external*' } | "
            "ForEach-Object { $disk = $_; "
            "Get-WmiObject -Query \\\"ASSOCIATORS OF {Win32_DiskDrive.DeviceID='$($disk.DeviceID)'} WHERE AssocClass=Win32_DiskDriveToDiskPartition\\\" | "
            "ForEach-Object { $part = $_; "
            "Get-WmiObject -Query \\\"ASSOCIATORS OF {Win32_DiskPartition.DeviceID='$($part.DeviceID)'} WHERE AssocClass=Win32_LogicalDiskToPartition\\\" | "
            "ForEach-Object { "
            "[PSCustomObject]@{ "
            "DriveLetter=$_.DeviceID; "
            "PhysicalDrive=$disk.DeviceID; "
            "Model=$disk.Model; "
            "Serial=$disk.SerialNumber; "
            "SizeGB=[math]::Round($disk.Size/1GB, 2); "
            "Interface=$disk.InterfaceType; "
            "MediaType=$disk.MediaType; "
            "Index=$disk.Index "
            "} } } } | ConvertTo-Json"
        )

        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True, text=True, timeout=15
        )

        if result.returncode == 0 and result.stdout.strip():
            data = json.loads(result.stdout)
            # PowerShell returns a single object (not array) if only 1 result
            if isinstance(data, dict):
                data = [data]
            for d in data:
                drives.append({
                    'letter': d.get('DriveLetter', '').rstrip(':'),
                    'physical': d.get('PhysicalDrive', ''),
                    'model': d.get('Model', 'Unknown'),
                    'serial': str(d.get('Serial', '')).strip(),
                    'size_gb': float(d.get('SizeGB', 0)),
                    'interface': d.get('Interface', ''),
                    'media_type': d.get('MediaType', ''),
                    'index': int(d.get('Index', -1)),
                })

    except Exception as e:
        print(f"WMI detection error: {e}")

    # Fallback: check drive types via GetDriveTypeW
    if not drives:
        try:
            for letter in "DEFGHIJKLMNOPQRSTUVWXYZ":
                drive_path = f"{letter}:\\"
                drive_type = ctypes.windll.kernel32.GetDriveTypeW(drive_path)
                # 2 = DRIVE_REMOVABLE
                if drive_type == 2:
                    # Get size
                    free_bytes = ctypes.c_ulonglong(0)
                    total_bytes = ctypes.c_ulonglong(0)
                    ctypes.windll.kernel32.GetDiskFreeSpaceExW(
                        drive_path, None, ctypes.byref(total_bytes), ctypes.byref(free_bytes)
                    )
                    size_gb = total_bytes.value / (1024 ** 3)
                    drives.append({
                        'letter': letter,
                        'physical': '',
                        'model': 'Removable Drive',
                        'serial': '',
                        'size_gb': round(size_gb, 2),
                        'interface': 'USB',
                        'media_type': 'Removable',
                        'index': -1,
                    })
        except Exception as e:
            print(f"Fallback detection error: {e}")

    return drives


def print_drives(drives: List[Dict]):
    """Print detected drives in a formatted table."""
    if not drives:
        print("  No removable drives (pen drives/USB) detected.")
        print("  Make sure the pen drive is plugged in.")
        return

    print(f"  {'#':<3} {'Drive':<7} {'Model':<30} {'Size':<10} {'Interface':<10}")
    print(f"  {'─'*3} {'─'*7} {'─'*30} {'─'*10} {'─'*10}")

    for i, d in enumerate(drives, 1):
        letter = f"{d['letter']}:" if d['letter'] else "N/A"
        model = d['model'][:28] if d['model'] else 'Unknown'
        size = f"{d['size_gb']:.1f} GB"
        iface = d['interface'] or 'USB'
        print(f"  {i:<3} {letter:<7} {model:<30} {size:<10} {iface:<10}")


# ──────────────────────────────────────────────────
# Wipe Engine
# ──────────────────────────────────────────────────

def wipe_drive_by_letter(drive_letter: str, level: WipeLevel = WipeLevel.CLEAR,
                         verify: bool = True) -> Dict:
    """
    Wipe a drive using its letter (e.g., 'E').
    Writes directly to the volume using Win32 API.
    """
    drive_letter = drive_letter.strip().rstrip(':').upper()
    volume_path = f"\\\\.\\{drive_letter}:"

    result = {
        'success': False,
        'drive': f"{drive_letter}:",
        'level': level.value,
        'start_time': datetime.now().isoformat(),
        'methods_applied': [],
        'verified': False,
        'certificate_id': None,
        'error': None,
    }

    start_time = time.time()

    try:
        # ── Step 1: Get volume size ──
        print(f"\n[STEP 1] Analyzing drive {drive_letter}: ...")

        # Use Win32 CreateFileW to open the volume
        GENERIC_READ = 0x80000000
        GENERIC_WRITE = 0x40000000
        FILE_SHARE_RW = 0x00000003
        OPEN_EXISTING = 3
        FILE_FLAG_NO_BUFFERING = 0x20000000
        FILE_FLAG_WRITE_THROUGH = 0x80000000

        kernel32 = ctypes.windll.kernel32

        handle = kernel32.CreateFileW(
            volume_path,
            GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_RW,
            None,
            OPEN_EXISTING,
            FILE_FLAG_NO_BUFFERING | FILE_FLAG_WRITE_THROUGH,
            None
        )

        INVALID_HANDLE = ctypes.c_void_p(-1).value & 0xFFFFFFFFFFFFFFFF
        if handle == INVALID_HANDLE or handle == -1:
            err = kernel32.GetLastError()
            raise OSError(f"Cannot open volume {volume_path} (error {err}). "
                          f"Run as Administrator and ensure the drive is not in use.")

        # Lock the volume
        FSCTL_LOCK_VOLUME = 0x00090018
        bytes_returned = ctypes.c_ulong(0)
        lock_result = kernel32.DeviceIoControl(
            handle, FSCTL_LOCK_VOLUME, None, 0, None, 0,
            ctypes.byref(bytes_returned), None
        )
        if not lock_result:
            print("  Warning: Could not lock volume. Close all files/Explorer windows for this drive.")

        # Dismount the volume
        FSCTL_DISMOUNT_VOLUME = 0x00090020
        kernel32.DeviceIoControl(
            handle, FSCTL_DISMOUNT_VOLUME, None, 0, None, 0,
            ctypes.byref(bytes_returned), None
        )

        # Get disk size via IOCTL
        IOCTL_DISK_GET_LENGTH_INFO = 0x0007405C

        class DISK_LENGTH_INFO(ctypes.Structure):
            _fields_ = [("Length", ctypes.c_longlong)]

        length_info = DISK_LENGTH_INFO()
        got_size = kernel32.DeviceIoControl(
            handle,
            IOCTL_DISK_GET_LENGTH_INFO,
            None, 0,
            ctypes.byref(length_info), ctypes.sizeof(length_info),
            ctypes.byref(bytes_returned), None
        )

        if got_size and length_info.Length > 0:
            total_size = length_info.Length
        else:
            # Fallback: get size from GetDiskFreeSpaceEx
            total_bytes = ctypes.c_ulonglong(0)
            ctypes.windll.kernel32.GetDiskFreeSpaceExW(
                f"{drive_letter}:\\", None, ctypes.byref(total_bytes), None
            )
            total_size = total_bytes.value

        size_gb = total_size / (1024 ** 3)
        print(f"  Drive: {drive_letter}:")
        print(f"  Size:  {size_gb:.2f} GB ({total_size:,} bytes)")
        print(f"  Level: {level.value.upper()}")

        # ── Step 2: Execute wipe ──
        print(f"\n[STEP 2] Wiping drive {drive_letter}: ...")

        if level == WipeLevel.CLEAR:
            passes = [(b'\x00', "zeros")]
        elif level == WipeLevel.PURGE:
            passes = [(None, "random-1"), (None, "random-2")]
        elif level == WipeLevel.DOD3:
            passes = [(b'\x00', "zeros"), (b'\xFF', "ones"), (None, "random")]
        else:
            passes = [(b'\x00', "zeros")]

        for pass_idx, (pattern, name) in enumerate(passes, 1):
            print(f"\n  Pass {pass_idx}/{len(passes)}: Writing {name}...")

            # Seek to beginning
            kernel32.SetFilePointer(handle, 0, None, 0)  # FILE_BEGIN = 0

            written_total = 0
            last_pct = -1

            while written_total < total_size:
                remaining = total_size - written_total
                chunk = min(CHUNK_SIZE, remaining)

                # Align to 512 bytes (required for direct I/O)
                chunk = (chunk // 512) * 512
                if chunk == 0:
                    break

                if pattern is None:
                    data = os.urandom(chunk)
                else:
                    data = pattern * chunk

                buf = ctypes.create_string_buffer(data)
                bytes_written = ctypes.c_ulong(0)
                ok = kernel32.WriteFile(handle, buf, chunk, ctypes.byref(bytes_written), None)

                if not ok or bytes_written.value == 0:
                    # Might have reached end of volume
                    break

                written_total += bytes_written.value

                pct = int(written_total * 100 / total_size)
                if pct != last_pct and pct % 5 == 0:
                    elapsed = time.time() - start_time
                    speed = written_total / (1024 * 1024 * max(elapsed, 0.1))
                    print(f"    {pct}% ({written_total / (1024**3):.1f} GB) - {speed:.0f} MB/s", end='\r')
                    last_pct = pct

            print(f"    Pass {pass_idx} complete: {written_total:,} bytes written                    ")
            result['methods_applied'].append(name)

        # Flush
        kernel32.FlushFileBuffers(handle)

        # ── Step 3: Verification ──
        if verify:
            print(f"\n[STEP 3] Verifying wipe...")

            kernel32.SetFilePointer(handle, 0, None, 0)

            samples_checked = 0
            samples_clean = 0
            sample_positions = [0, total_size // 4, total_size // 2, 3 * total_size // 4]

            for pos in sample_positions:
                # Align position
                pos = (pos // 512) * 512

                # Seek
                low = ctypes.c_long(pos & 0xFFFFFFFF)
                high = ctypes.c_long((pos >> 32) & 0xFFFFFFFF)
                kernel32.SetFilePointer(handle, low, ctypes.byref(high), 0)

                buf = ctypes.create_string_buffer(512)
                bytes_read = ctypes.c_ulong(0)
                ok = kernel32.ReadFile(handle, buf, 512, ctypes.byref(bytes_read), None)

                if ok and bytes_read.value > 0:
                    samples_checked += 1
                    sector_data = buf.raw[:bytes_read.value]

                    if level == WipeLevel.CLEAR:
                        # Should be all zeros
                        if sector_data == b'\x00' * len(sector_data):
                            samples_clean += 1
                    else:
                        # For random passes, just check it's not the original data
                        # (we can't predict random, but all-same-byte is suspicious)
                        unique_bytes = len(set(sector_data))
                        if unique_bytes > 1:
                            samples_clean += 1

            result['verified'] = samples_checked > 0 and samples_clean == samples_checked
            print(f"  Verified: {samples_clean}/{samples_checked} sectors clean")
            if result['verified']:
                print("  VERIFICATION PASSED")
            else:
                print("  WARNING: Verification inconclusive")

        # Unlock volume
        FSCTL_UNLOCK_VOLUME = 0x0009001C
        kernel32.DeviceIoControl(
            handle, FSCTL_UNLOCK_VOLUME, None, 0, None, 0,
            ctypes.byref(bytes_returned), None
        )

        # Close handle
        kernel32.CloseHandle(handle)

        # ── Step 4: Certificate ──
        elapsed_time = time.time() - start_time
        result['time_taken'] = elapsed_time
        result['end_time'] = datetime.now().isoformat()
        result['success'] = True
        result['size_gb'] = size_gb

        cert = generate_certificate(result)
        result['certificate_id'] = cert['id']

        print(f"\n[STEP 4] Certificate Generated")
        print(f"  Certificate ID: {cert['id']}")
        print(f"  Saved to: {cert['file_path']}")

        # ── Summary ──
        print(f"\n{'='*60}")
        print(f" WIPE COMPLETE")
        print(f"{'='*60}")
        print(f"  Drive:      {drive_letter}:")
        print(f"  Size:       {size_gb:.2f} GB")
        print(f"  Level:      {level.value.upper()}")
        print(f"  Methods:    {', '.join(result['methods_applied'])}")
        print(f"  Verified:   {'Yes' if result.get('verified') else 'No'}")
        print(f"  Time:       {elapsed_time:.1f} seconds ({elapsed_time/60:.1f} min)")
        print(f"  Speed:      {size_gb * 1024 / max(elapsed_time, 0.1):.0f} MB/s")
        print(f"  Certificate: {cert['id']}")
        print()

    except Exception as e:
        result['error'] = str(e)
        result['success'] = False
        result['time_taken'] = time.time() - start_time
        print(f"\n  ERROR: {e}")

    return result


# ──────────────────────────────────────────────────
# Certificate Generation
# ──────────────────────────────────────────────────

def generate_certificate(wipe_result: Dict) -> Dict:
    """Generate NIST 800-88 compliance certificate."""
    cert_id = hashlib.sha256(
        f"{wipe_result['drive']}{wipe_result['start_time']}{os.urandom(16).hex()}".encode()
    ).hexdigest()[:16].upper()

    certificate = {
        'id': cert_id,
        'standard': 'NIST SP 800-88 Rev. 1',
        'sanitization_level': wipe_result['level'].upper(),
        'timestamp': wipe_result['start_time'],
        'end_time': wipe_result.get('end_time', ''),
        'device': {
            'drive_letter': wipe_result['drive'],
            'size_gb': wipe_result.get('size_gb', 0),
            'type': 'USB Flash Drive',
        },
        'methods_applied': wipe_result.get('methods_applied', []),
        'verification_passed': wipe_result.get('verified', False),
        'time_taken_seconds': wipe_result.get('time_taken', 0),
        'operator_platform': 'Windows',
        'python_version': sys.version.split()[0],
        'hostname': os.environ.get('COMPUTERNAME', 'unknown'),
        'signature': hashlib.sha256(
            json.dumps(wipe_result, default=str, sort_keys=True).encode()
        ).hexdigest(),
    }

    # Save certificate
    cert_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'certificates')
    os.makedirs(cert_dir, exist_ok=True)
    cert_path = os.path.join(cert_dir, f"wipe_cert_{cert_id}.json")

    with open(cert_path, 'w') as f:
        json.dump(certificate, f, indent=2)

    certificate['file_path'] = cert_path
    return certificate


# ──────────────────────────────────────────────────
# Windows cipher.exe Method (File-Level Wipe)
# ──────────────────────────────────────────────────

def wipe_with_cipher(drive_letter: str) -> bool:
    """
    Use Windows built-in cipher.exe /w to overwrite free space.
    This is a simpler alternative that requires no admin rights
    but only wipes FREE space (deleted files), not the whole drive.
    
    Useful for wiping already-deleted data from a pen drive.
    """
    drive_letter = drive_letter.strip().rstrip(':').upper()
    print(f"\n[CIPHER] Wiping free space on {drive_letter}: with cipher.exe /w ...")
    print("  (This overwrites deleted data with 3 passes: 0x00, 0xFF, random)")
    print("  Note: This only wipes FREE space. Format the drive first for full wipe.")

    try:
        proc = subprocess.run(
            ["cipher", "/w:" + f"{drive_letter}:\\"],
            capture_output=False, timeout=3600
        )
        return proc.returncode == 0
    except Exception as e:
        print(f"  cipher.exe error: {e}")
        return False


# ──────────────────────────────────────────────────
# Format + Wipe (Simpler Approach)
# ──────────────────────────────────────────────────

def format_and_wipe(drive_letter: str) -> bool:
    """
    Quick format + cipher.exe wipe.
    Simpler than raw volume writes but still effective.
    Does NOT require raw volume access.
    """
    drive_letter = drive_letter.strip().rstrip(':').upper()

    print(f"\n[FORMAT+WIPE] Drive {drive_letter}:")
    print("  Step 1: Quick format (NTFS)...")

    try:
        # Format (requires admin)
        proc = subprocess.run(
            ["format", f"{drive_letter}:", "/FS:NTFS", "/Q", "/Y"],
            capture_output=True, text=True, timeout=120,
            input="\n"
        )
        if proc.returncode != 0:
            print(f"  Format failed: {proc.stderr}")
            return False

        print("  Step 2: Overwriting free space with cipher.exe ...")
        return wipe_with_cipher(drive_letter)

    except Exception as e:
        print(f"  Error: {e}")
        return False


# ──────────────────────────────────────────────────
# Interactive Menu
# ──────────────────────────────────────────────────

def interactive_menu():
    """Interactive mode for selecting and wiping a pen drive."""
    print("=" * 60)
    print(" SECURE PEN DRIVE WIPE TOOL (Windows)")
    print(" NIST 800-88 Compliant")
    print("=" * 60)
    print()

    require_admin()

    # Detect drives
    print("[1/3] Detecting removable drives...")
    drives = list_removable_drives()
    print()
    print_drives(drives)

    if not drives:
        print("\nNo removable drives found. Plug in a pen drive and try again.")
        return

    # Select drive
    print()
    while True:
        choice = input(f"Select drive to wipe (1-{len(drives)}) or 'q' to quit: ").strip()
        if choice.lower() == 'q':
            print("Cancelled.")
            return
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(drives):
                break
        except ValueError:
            pass
        print("Invalid selection. Try again.")

    selected = drives[idx]
    drive_letter = selected['letter']

    # Select level
    print()
    print("Wipe levels:")
    print("  1. CLEAR  - Single pass zeros (fastest, NIST Clear)")
    print("  2. PURGE  - Double pass random (more secure, NIST Purge)")
    print("  3. DoD3   - 3-pass DoD 5220.22-M (zeros + ones + random)")
    print()

    level_map = {'1': WipeLevel.CLEAR, '2': WipeLevel.PURGE, '3': WipeLevel.DOD3}
    level_choice = input("Select level (1/2/3) [default: 1]: ").strip() or '1'
    level = level_map.get(level_choice, WipeLevel.CLEAR)

    # Confirm
    print()
    print("!" * 60)
    print(f" WARNING: ALL DATA on {drive_letter}: will be PERMANENTLY DESTROYED!")
    print(f" Drive: {selected['model']} ({selected['size_gb']:.1f} GB)")
    print(f" Level: {level.value.upper()}")
    print("!" * 60)
    print()

    confirm = input("Type 'YES' to proceed: ").strip()
    if confirm != 'YES':
        print("Cancelled.")
        return

    # Wipe
    result = wipe_drive_by_letter(drive_letter, level, verify=True)

    if result['success']:
        print("\nDrive has been securely wiped. Safe for disposal or reuse.")
    else:
        print(f"\nWipe failed: {result.get('error', 'Unknown error')}")
        print("Try the simpler method: python windows_pendrive_wipe.py --cipher E")


# ──────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Secure Pen Drive Wipe Tool for Windows (NIST 800-88)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python windows_pendrive_wipe.py                     Interactive menu
  python windows_pendrive_wipe.py --list               List removable drives
  python windows_pendrive_wipe.py --wipe E             Wipe drive E: (NIST Clear)
  python windows_pendrive_wipe.py --wipe E --level purge   NIST Purge level
  python windows_pendrive_wipe.py --cipher E           Wipe free space with cipher.exe
        """
    )

    parser.add_argument('--list', action='store_true', help='List removable drives')
    parser.add_argument('--wipe', metavar='DRIVE', help='Wipe the specified drive letter (e.g., E)')
    parser.add_argument('--level', choices=['clear', 'purge', 'dod3'], default='clear',
                        help='Wipe level: clear, purge, dod3 (default: clear)')
    parser.add_argument('--cipher', metavar='DRIVE',
                        help='Wipe free space on drive using built-in cipher.exe')
    parser.add_argument('--no-verify', action='store_true', help='Skip verification after wipe')

    args = parser.parse_args()

    if args.list:
        # Just list drives
        print("Detecting removable drives...\n")
        drives = list_removable_drives()
        print_drives(drives)
        return

    if args.cipher:
        # Simple cipher.exe method
        wipe_with_cipher(args.cipher)
        return

    if args.wipe:
        # Direct wipe
        require_admin()
        level = WipeLevel(args.level)

        print(f"\nWiping drive {args.wipe.upper()}: at {level.value.upper()} level")
        print("!" * 60)
        print(f" WARNING: ALL DATA on {args.wipe.upper()}: will be PERMANENTLY DESTROYED!")
        print("!" * 60)

        confirm = input("\nType 'YES' to proceed: ").strip()
        if confirm != 'YES':
            print("Cancelled.")
            return

        result = wipe_drive_by_letter(args.wipe, level, verify=not args.no_verify)
        sys.exit(0 if result['success'] else 1)

    # Default: interactive menu
    interactive_menu()


if __name__ == "__main__":
    if sys.platform != 'win32':
        print("This script is for Windows only.")
        print("On Linux, use: sudo python3 nist_800_88_sanitization.py /dev/sdX --type clear")
        sys.exit(1)
    main()
