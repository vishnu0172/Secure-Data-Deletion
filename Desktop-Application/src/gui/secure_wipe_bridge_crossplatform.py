#!/usr/bin/env python3
"""
Cross-platform Python bridge to C++ Secure Wipe Engine
Supports both Linux and Windows operating systems
"""

import ctypes
import os
import sys
import platform
from ctypes import Structure, POINTER, c_void_p, c_char_p, c_int, c_uint64, c_double, c_bool, c_char
from enum import IntEnum
from typing import List, Optional, Callable, Dict, Any
from dataclasses import dataclass
import threading
import time

# Detect operating system
IS_WINDOWS = platform.system() == 'Windows'
IS_LINUX = platform.system() == 'Linux'
IS_MAC = platform.system() == 'Darwin'

def get_library_path():
    """Get the appropriate library path based on the operating system"""
    base_dir = os.path.dirname(os.path.dirname(__file__))
    
    if IS_WINDOWS:
        # Windows library paths
        lib_name = 'secure_wipe_engine.dll'
        possible_paths = [
            os.path.join(base_dir, '..', 'build', 'Release', lib_name),
            os.path.join(base_dir, '..', 'build', 'Debug', lib_name),
            os.path.join(base_dir, '..', 'build', lib_name),
            os.path.join(os.getcwd(), lib_name),
            lib_name  # Let Windows search in PATH
        ]
    elif IS_LINUX:
        # Linux library paths
        lib_name = 'libsecure_wipe_engine.so'
        possible_paths = [
            os.path.join(base_dir, '..', 'build', lib_name),
            './build/' + lib_name,
            '../build/' + lib_name,
            '../../build/' + lib_name,
            '/usr/local/lib/' + lib_name,
            '/usr/lib/' + lib_name
        ]
    elif IS_MAC:
        # macOS library paths
        lib_name = 'libsecure_wipe_engine.dylib'
        possible_paths = [
            os.path.join(base_dir, '..', 'build', lib_name),
            './build/' + lib_name,
            '../build/' + lib_name,
            '/usr/local/lib/' + lib_name
        ]
    else:
        raise OSError(f"Unsupported operating system: {platform.system()}")
    
    # Find the first existing path
    for path in possible_paths:
        if os.path.exists(path):
            return os.path.abspath(path)
    
    # Return the first path as fallback (will raise error if not found)
    return possible_paths[0]

class DeviceType(IntEnum):
    HDD_SATA = 0
    HDD_SAS = 1
    SSD_SATA = 2
    SSD_NVME = 3
    USB_FLASH = 4
    MEMORY_CARD = 5
    OPTICAL_DISC = 6
    EMMC = 7
    UFS = 8
    UNKNOWN = 9

class WipeMethod(IntEnum):
    HARDWARE_CRYPTO_ERASE = 0
    ATA_SECURE_ERASE = 1
    NVME_FORMAT = 2
    NVME_SANITIZE = 3
    PATTERN_OVERWRITE = 4
    RANDOM_OVERWRITE = 5
    ZERO_FILL = 6
    TRIM_FILL = 7
    # Windows-specific methods
    WINDOWS_CIPHER = 8  # Windows cipher.exe
    WINDOWS_SDELETE = 9  # SysInternals SDelete

class WipeStatus(IntEnum):
    NOT_STARTED = 0
    INITIALIZING = 1
    ANALYZING_DEVICE = 2
    REMOVING_PROTECTIONS = 3
    WIPING = 4
    VERIFYING = 5
    COMPLETED = 6
    FAILED = 7
    CANCELLED = 8

# C structures - Fixed size arrays for stable ABI
class CDeviceInfo(Structure):
    _fields_ = [
        ("path", c_char * 256),
        ("vendor", c_char * 128),
        ("model", c_char * 128),
        ("serial", c_char * 128),
        ("type", c_int),
        ("size_bytes", c_uint64),
        ("supports_secure_erase", c_int),
        ("supports_crypto_erase", c_int),
        ("supports_sanitize", c_int),
        ("supports_trim", c_int),
        ("has_hpa", c_int),
        ("has_dco", c_int),
        ("interface_name", c_char * 32)
    ]

class CWipeProgress(Structure):
    _fields_ = [
        ("status", c_int),
        ("percentage", c_double),
        ("bytes_wiped", c_uint64),
        ("total_bytes", c_uint64),
        ("time_elapsed_seconds", c_int),
        ("time_remaining_seconds", c_int),
        ("current_method", c_int),
        ("current_operation", c_char * 128),
        ("error_message", c_char * 256)
    ]

class CWipeResult(Structure):
    _fields_ = [
        ("success", c_int),
        ("total_time_seconds", c_int),
        ("methods_used", c_int * 16),
        ("methods_count", c_int),
        ("certificate_id", c_char * 64),
        ("verification_hash", c_char * 65),
        ("error_message", c_char * 256),
        ("certificate_path", c_char * 512)
    ]

# Python data classes
@dataclass
class DeviceInfo:
    path: str
    vendor: str
    model: str
    serial: str
    type: DeviceType
    size_bytes: int
    supports_secure_erase: bool
    supports_crypto_erase: bool
    supports_sanitize: bool
    supports_trim: bool
    has_hpa: bool
    has_dco: bool
    interface: str
    
    @property
    def size_gb(self) -> float:
        return self.size_bytes / (1024 ** 3)
    
    @property
    def type_name(self) -> str:
        return DeviceType(self.type).name
    
    @property
    def windows_path(self) -> str:
        """Convert to Windows physical drive path if on Windows"""
        if IS_WINDOWS and self.path.startswith("/dev/"):
            # Convert /dev/sdX to \\.\PhysicalDriveN
            import re
            match = re.search(r'/dev/sd([a-z])', self.path)
            if match:
                drive_letter = match.group(1)
                drive_num = ord(drive_letter) - ord('a')
                return f"\\\\.\\PhysicalDrive{drive_num}"
        return self.path

@dataclass
class WipeProgress:
    status: WipeStatus
    percentage: float
    bytes_wiped: int
    total_bytes: int
    time_elapsed_seconds: int
    time_remaining_seconds: int
    current_method: WipeMethod
    current_operation: str
    error_message: str
    
    @property
    def status_name(self) -> str:
        return WipeStatus(self.status).name
    
    @property
    def method_name(self) -> str:
        return WipeMethod(self.current_method).name

@dataclass
class WipeResult:
    success: bool
    total_time_seconds: int
    methods_used: List[WipeMethod]
    certificate_id: str
    verification_hash: str
    error_message: str
    certificate_path: str = ""

# Progress callback type
ProgressCallback = Callable[[WipeProgress], None]

class SecureWipeEngine:
    """Cross-platform Python wrapper for C++ SecureWipeEngine"""
    
    def __init__(self):
        # Load the appropriate library for the OS
        lib_path = get_library_path()
        
        try:
            if IS_WINDOWS:
                # Windows-specific loading with explicit calling convention
                self.lib = ctypes.WinDLL(lib_path)
            else:
                self.lib = ctypes.CDLL(lib_path)
        except OSError as e:
            raise RuntimeError(f"Could not load secure wipe library from {lib_path}: {e}")
        
        # Define function signatures
        self._setup_function_signatures()
        
        # Create engine instance
        self.engine = self.lib.create_engine()
        if not self.engine:
            raise RuntimeError("Failed to create secure wipe engine")
        
        # Progress callback storage
        self._progress_callback = None
        self._c_progress_callback = None
    
    def __del__(self):
        if hasattr(self, 'engine') and self.engine:
            self.lib.destroy_engine(self.engine)
    
    def _setup_function_signatures(self):
        """Setup ctypes function signatures for the C API"""
        
        # Engine management
        self.lib.create_engine.argtypes = []
        self.lib.create_engine.restype = c_void_p
        
        self.lib.destroy_engine.argtypes = [c_void_p]
        self.lib.destroy_engine.restype = None
        
        # Device detection
        self.lib.detect_devices.argtypes = [c_void_p, POINTER(POINTER(CDeviceInfo)), POINTER(c_int)]
        self.lib.detect_devices.restype = c_int
        
        self.lib.free_device_list.argtypes = [POINTER(CDeviceInfo), c_int]
        self.lib.free_device_list.restype = None
        
        # Wipe operations
        self.lib.set_wipe_method.argtypes = [c_void_p, c_int]
        self.lib.set_wipe_method.restype = None
        
        self.lib.set_verification_enabled.argtypes = [c_void_p, c_int]
        self.lib.set_verification_enabled.restype = None
        
        self.lib.set_overwrite_passes.argtypes = [c_void_p, c_int]
        self.lib.set_overwrite_passes.restype = None
        
        # Progress callback type
        self.PROGRESS_CALLBACK = ctypes.CFUNCTYPE(None, POINTER(CWipeProgress), c_void_p)
        
        self.lib.start_wipe.argtypes = [c_void_p, c_char_p, self.PROGRESS_CALLBACK, c_void_p]
        self.lib.start_wipe.restype = c_int
        
        self.lib.cancel_wipe.argtypes = [c_void_p]
        self.lib.cancel_wipe.restype = None
        
        self.lib.is_wipe_in_progress.argtypes = [c_void_p]
        self.lib.is_wipe_in_progress.restype = c_int
        
        self.lib.get_wipe_result.argtypes = [c_void_p, POINTER(CWipeResult)]
        self.lib.get_wipe_result.restype = c_int
    
    def detect_devices(self) -> List[DeviceInfo]:
        """Detect all available storage devices"""
        device_list = POINTER(CDeviceInfo)()
        count = c_int()
        
        result = self.lib.detect_devices(self.engine, ctypes.byref(device_list), ctypes.byref(count))
        if result != 0:
            raise RuntimeError("Failed to detect devices")
        
        devices = []
        for i in range(count.value):
            c_dev = device_list[i]
            
            # Convert device path for Windows if needed
            device_path = c_dev.path.decode('utf-8', errors='ignore')
            if IS_WINDOWS:
                # Windows-specific path handling
                if not device_path.startswith("\\\\.\\"):
                    # Convert numeric drive to Windows format
                    try:
                        drive_num = int(device_path)
                        device_path = f"\\\\.\\PhysicalDrive{drive_num}"
                    except ValueError:
                        pass
            
            dev = DeviceInfo(
                path=device_path,
                vendor=c_dev.vendor.decode('utf-8', errors='ignore'),
                model=c_dev.model.decode('utf-8', errors='ignore'),
                serial=c_dev.serial.decode('utf-8', errors='ignore'),
                type=DeviceType(c_dev.type),
                size_bytes=c_dev.size_bytes,
                supports_secure_erase=bool(c_dev.supports_secure_erase),
                supports_crypto_erase=bool(c_dev.supports_crypto_erase),
                supports_sanitize=bool(c_dev.supports_sanitize),
                supports_trim=bool(c_dev.supports_trim),
                has_hpa=bool(c_dev.has_hpa),
                has_dco=bool(c_dev.has_dco),
                interface=c_dev.interface_name.decode('utf-8', errors='ignore')
            )
            devices.append(dev)
        
        # Free the device list
        if device_list:
            self.lib.free_device_list(device_list, count)
        
        return devices
    
    def set_wipe_method(self, method: WipeMethod):
        """Set the wipe method to use"""
        self.lib.set_wipe_method(self.engine, int(method))
    
    def set_verification_enabled(self, enabled: bool):
        """Enable/disable post-wipe verification"""
        self.lib.set_verification_enabled(self.engine, int(enabled))
    
    def set_overwrite_passes(self, passes: int):
        """Set number of overwrite passes for overwrite methods"""
        self.lib.set_overwrite_passes(self.engine, passes)
    
    def start_wipe(self, device_path: str, progress_callback: Optional[ProgressCallback] = None) -> bool:
        """Start wiping the specified device"""
        
        # Convert Windows path if needed
        if IS_WINDOWS and not device_path.startswith("\\\\.\\"):
            # Ensure proper Windows physical drive path format
            if device_path.startswith("/dev/"):
                # Convert Linux-style path
                import re
                match = re.search(r'/dev/sd([a-z])', device_path)
                if match:
                    drive_letter = match.group(1)
                    drive_num = ord(drive_letter) - ord('a')
                    device_path = f"\\\\.\\PhysicalDrive{drive_num}"
        
        # Store the Python callback
        self._progress_callback = progress_callback
        
        # Create C callback wrapper
        def c_callback_wrapper(progress_ptr, user_data):
            if self._progress_callback and progress_ptr:
                progress = progress_ptr.contents
                py_progress = WipeProgress(
                    status=WipeStatus(progress.status),
                    percentage=progress.percentage,
                    bytes_wiped=progress.bytes_wiped,
                    total_bytes=progress.total_bytes,
                    time_elapsed_seconds=progress.time_elapsed_seconds,
                    time_remaining_seconds=progress.time_remaining_seconds,
                    current_method=WipeMethod(progress.current_method),
                    current_operation=progress.current_operation.decode('utf-8', errors='ignore'),
                    error_message=progress.error_message.decode('utf-8', errors='ignore')
                )
                self._progress_callback(py_progress)
        
        # Keep reference to C callback to prevent garbage collection
        self._c_progress_callback = self.PROGRESS_CALLBACK(c_callback_wrapper)
        
        # Start the wipe
        result = self.lib.start_wipe(
            self.engine,
            device_path.encode('utf-8'),
            self._c_progress_callback if progress_callback else None,
            None
        )
        
        return result == 0
    
    def cancel_wipe(self):
        """Cancel the ongoing wipe operation"""
        self.lib.cancel_wipe(self.engine)
    
    def is_wipe_in_progress(self) -> bool:
        """Check if a wipe operation is in progress"""
        return bool(self.lib.is_wipe_in_progress(self.engine))
    
    def get_wipe_result(self) -> Optional[WipeResult]:
        """Get the result of the last wipe operation"""
        c_result = CWipeResult()
        
        if self.lib.get_wipe_result(self.engine, ctypes.byref(c_result)) != 0:
            return None
        
        # Convert methods used
        methods = []
        for i in range(c_result.methods_count):
            methods.append(WipeMethod(c_result.methods_used[i]))
        
        return WipeResult(
            success=bool(c_result.success),
            total_time_seconds=c_result.total_time_seconds,
            methods_used=methods,
            certificate_id=c_result.certificate_id.decode('utf-8', errors='ignore'),
            verification_hash=c_result.verification_hash.decode('utf-8', errors='ignore'),
            error_message=c_result.error_message.decode('utf-8', errors='ignore'),
            certificate_path=c_result.certificate_path.decode('utf-8', errors='ignore')
        )

class SecureWipeEngineAsync(SecureWipeEngine):
    """Async wrapper with thread safety for GUI applications"""
    
    def __init__(self):
        super().__init__()
        self._lock = threading.Lock()
    
    def detect_devices(self) -> List[DeviceInfo]:
        with self._lock:
            return super().detect_devices()
    
    def start_wipe(self, device_path: str, progress_callback: Optional[ProgressCallback] = None) -> bool:
        with self._lock:
            return super().start_wipe(device_path, progress_callback)
    
    def cancel_wipe(self):
        with self._lock:
            super().cancel_wipe()
    
    def is_wipe_in_progress(self) -> bool:
        with self._lock:
            return super().is_wipe_in_progress()
    
    def get_wipe_result(self) -> Optional[WipeResult]:
        with self._lock:
            return super().get_wipe_result()

# Windows-specific helper functions
if IS_WINDOWS:
    import subprocess
    import json
    
    def get_windows_drives_wmi():
        """Get drive information using Windows WMI"""
        try:
            # Use wmic command to get disk information
            cmd = 'wmic diskdrive get DeviceID,Model,Size,SerialNumber,MediaType /format:csv'
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                drives = []
                
                for line in lines[2:]:  # Skip header lines
                    if line.strip():
                        parts = line.split(',')
                        if len(parts) >= 6:
                            drive = {
                                'device_id': parts[2],
                                'media_type': parts[3],
                                'model': parts[4],
                                'serial': parts[5],
                                'size': parts[6] if len(parts) > 6 else '0'
                            }
                            drives.append(drive)
                
                return drives
        except Exception as e:
            print(f"Error getting Windows drives: {e}")
        
        return []
    
    def is_admin():
        """Check if running with administrator privileges on Windows"""
        try:
            import ctypes
            return ctypes.windll.shell32.IsUserAnAdmin()
        except:
            return False
else:
    def is_admin():
        """Check if running with root privileges on Unix-like systems"""
        if hasattr(os, 'geteuid'):
            return os.geteuid() == 0
        elif os.name == 'nt':
            try:
                import ctypes
                return ctypes.windll.shell32.IsUserAnAdmin() != 0
            except Exception:
                return False
        return False

# Export the appropriate class based on requirements
__all__ = ['SecureWipeEngineAsync', 'WipeProgress', 'WipeStatus', 'WipeResult', 'WipeMethod', 'DeviceType', 'is_admin']
