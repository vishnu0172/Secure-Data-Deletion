# PenDrive-Wipe — Portable USB Wipe Station

A self-contained, portable data wiping toolkit designed to live on a USB pen drive.
Insert into any Windows PC, launch, and securely erase drives with NIST SP 800-88 compliance.

## Components

| File | Purpose |
|------|---------|
| `portable_wipe_ui.py` | GUI wipe application (tkinter) — runs from the pen drive |
| `windows_pendrive_wipe.py` | CLI wipe tool for Windows |
| `setup_pendrive.py` | Deploy wipe station to any USB drive |
| `certificates/` | NIST sanitization certificates saved here |
| `logs/` | Session logs saved here |

## How It Works

1. **Deploy**: Run `setup_pendrive.py E` to set up drive E: as a wipe station
2. **Insert**: Plug the USB into any Windows PC
3. **Launch**: Double-click `WIPE_STATION.bat` or run `portable_wipe_ui.py`
4. **Select**: Choose a drive on the host PC to wipe
5. **Wipe**: Pick an algorithm and confirm — all data is permanently destroyed
6. **Certificate**: Proof of sanitization saved to the pen drive

## Usage

### GUI Mode (Recommended)
```powershell
python portable_wipe_ui.py              # Normal launch
python portable_wipe_ui.py --admin      # Launch with admin privileges
```

### CLI Mode
```powershell
python windows_pendrive_wipe.py --list                  # List removable drives
python windows_pendrive_wipe.py --wipe E --level clear   # NIST Clear (1-pass)
python windows_pendrive_wipe.py --wipe E --level purge   # NIST Purge (2-pass)
python windows_pendrive_wipe.py --wipe E --level dod3    # DoD 3-pass
python windows_pendrive_wipe.py --cipher E               # cipher.exe (no admin)
```

### Deploy to USB
```powershell
python setup_pendrive.py F              # Set up drive F: as wipe station
```

## Wipe Methods

| Method | Passes | Security | Admin Required |
|--------|--------|----------|----------------|
| NIST Clear | 1 | Standard | Yes |
| NIST Purge | 2 | High | Yes |
| DoD 3-Pass | 3 | High | Yes |
| DoD 7-Pass | 7 | Very High | Yes |
| Cipher.exe | 3 | Standard | No |

## Safety Features

- System drive (C:) automatically blocked
- The pen drive itself excluded from wipe targets
- Double confirmation required before any wipe
- All actions logged to the pen drive
- JSON certificates with SHA-256 signatures

## Requirements

- Python 3.8+ on the host PC
- Windows 10/11
- Administrator privileges for raw disk wipe (cipher.exe works without)
- Zero pip dependencies — uses only Python standard library + tkinter
