#!/usr/bin/env python3
"""
Python bridge to C++ Secure Wipe Engine
Provides high-level Python interface to kernel-level C++ operations
"""

import ctypes
import os
import sys
from ctypes import Structure, POINTER, c_void_p, c_char_p, c_int, c_uint64, c_double, c_bool, c_char
from enum import IntEnum
from typing import List, Optional, Callable, Dict, Any
from dataclasses import dataclass
import threading
import time

# Add the build directory to the path
lib_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), '..', 'build', 'libsecure_wipe_engine.so')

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
    """Python wrapper for C++ SecureWipeEngine"""
    
    def __init__(self):
        # Load the shared library
        try:
            self.lib = ctypes.CDLL(lib_path)
        except OSError:
            # Fallback: try to find the library in common locations
            possible_paths = [
                './build/libsecure_wipe_engine.so',
                '../build/libsecure_wipe_engine.so',
                '../../build/libsecure_wipe_engine.so',
                '/usr/local/lib/libsecure_wipe_engine.so'
            ]
            
            for path in possible_paths:
                try:
                    self.lib = ctypes.CDLL(path)
                    break
                except OSError:
                    continue
            else:
                raise RuntimeError("Could not find libsecure_wipe_engine.so. Please build the C++ library first.")
        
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
        
        # Device operations
        self.lib.detect_devices.argtypes = [c_void_p, POINTER(CDeviceInfo), c_int]
        self.lib.detect_devices.restype = c_int
        
        self.lib.analyze_device.argtypes = [c_void_p, c_char_p, POINTER(CDeviceInfo)]
        self.lib.analyze_device.restype = c_int
        
        # Wiping operations
        self.lib.wipe_device.argtypes = [c_void_p, c_char_p, 
                                        ctypes.CFUNCTYPE(None, POINTER(CWipeProgress)),
                                        POINTER(CWipeResult)]
        self.lib.wipe_device.restype = c_int
        
        self.lib.cancel_wipe.argtypes = [c_void_p]
        self.lib.cancel_wipe.restype = None
        
        self.lib.is_wipe_in_progress.argtypes = [c_void_p]
        self.lib.is_wipe_in_progress.restype = c_int
        
        # Configuration
        self.lib.set_wipe_method.argtypes = [c_void_p, c_int]
        self.lib.set_wipe_method.restype = None
        
        self.lib.set_verification_enabled.argtypes = [c_void_p, c_int]
        self.lib.set_verification_enabled.restype = None
        
        self.lib.set_overwrite_passes.argtypes = [c_void_p, c_int]
        self.lib.set_overwrite_passes.restype = None
    
    def detect_devices(self) -> List[DeviceInfo]:
        """Detect all available storage devices"""
        max_devices = 32
        devices_array = (CDeviceInfo * max_devices)()
        
        count = self.lib.detect_devices(self.engine, devices_array, max_devices)
        
        devices = []
        for i in range(count):
            device = devices_array[i]
            devices.append(DeviceInfo(
                path=device.path.decode('utf-8'),
                vendor=device.vendor.decode('utf-8'),
                model=device.model.decode('utf-8'),
                serial=device.serial.decode('utf-8'),
                type=DeviceType(device.type),
                size_bytes=device.size_bytes,
                supports_secure_erase=bool(device.supports_secure_erase),
                supports_crypto_erase=bool(device.supports_crypto_erase),
                supports_sanitize=bool(device.supports_sanitize),
                supports_trim=bool(device.supports_trim),
                has_hpa=bool(device.has_hpa),
                has_dco=bool(device.has_dco),
                interface=device.interface_name.decode('utf-8')
            ))
        
        return devices
    
    def analyze_device(self, device_path: str) -> Optional[DeviceInfo]:
        """Analyze a specific device"""
        device_info = CDeviceInfo()
        result = self.lib.analyze_device(self.engine, device_path.encode('utf-8'), ctypes.byref(device_info))
        
        if result == 0:
            return None
        
        return DeviceInfo(
            path=device_info.path.decode('utf-8'),
            vendor=device_info.vendor.decode('utf-8'),
            model=device_info.model.decode('utf-8'),
            serial=device_info.serial.decode('utf-8'),
            type=DeviceType(device_info.type),
            size_bytes=device_info.size_bytes,
            supports_secure_erase=bool(device_info.supports_secure_erase),
            supports_crypto_erase=bool(device_info.supports_crypto_erase),
            supports_sanitize=bool(device_info.supports_sanitize),
            supports_trim=bool(device_info.supports_trim),
            has_hpa=bool(device_info.has_hpa),
            has_dco=bool(device_info.has_dco),
            interface=device_info.interface_name.decode('utf-8')
        )
    
    def wipe_device(self, device_path: str, progress_callback: Optional[ProgressCallback] = None) -> WipeResult:
        """Wipe a device with optional progress callback"""
        self._progress_callback = progress_callback
        
        # Create C callback if needed
        if progress_callback:
            def c_callback(c_progress):
                try:
                    progress = WipeProgress(
                        status=WipeStatus(c_progress.contents.status),
                        percentage=c_progress.contents.percentage,
                        bytes_wiped=c_progress.contents.bytes_wiped,
                        total_bytes=c_progress.contents.total_bytes,
                        time_elapsed_seconds=c_progress.contents.time_elapsed_seconds,
                        time_remaining_seconds=c_progress.contents.time_remaining_seconds,
                        current_method=WipeMethod(c_progress.contents.current_method),
                        current_operation=c_progress.contents.current_operation.decode('utf-8'),
                        error_message=c_progress.contents.error_message.decode('utf-8')
                    )
                    progress_callback(progress)
                except Exception as e:
                    print(f"Error in progress callback: {e}")
            
            self._c_progress_callback = ctypes.CFUNCTYPE(None, POINTER(CWipeProgress))(c_callback)
        else:
            self._c_progress_callback = None
        
        c_result = CWipeResult()
        success = self.lib.wipe_device(self.engine, device_path.encode('utf-8'), 
                                      self._c_progress_callback, ctypes.byref(c_result))
        
        # Convert methods array
        methods = []
        for i in range(c_result.methods_count):
            methods.append(WipeMethod(c_result.methods_used[i]))
        
        return WipeResult(
            success=bool(c_result.success),
            total_time_seconds=c_result.total_time_seconds,
            methods_used=methods,
            certificate_id=c_result.certificate_id.decode('utf-8'),
            verification_hash=c_result.verification_hash.decode('utf-8'),
            error_message=c_result.error_message.decode('utf-8'),
            certificate_path=c_result.certificate_path.decode('utf-8')
        )
    
    def cancel_wipe(self):
        """Cancel ongoing wipe operation"""
        self.lib.cancel_wipe(self.engine)
    
    def is_wipe_in_progress(self) -> bool:
        """Check if wipe is currently in progress"""
        return self.lib.is_wipe_in_progress(self.engine) == 1
    
    def set_wipe_method(self, method: WipeMethod):
        """Set preferred wipe method"""
        self.lib.set_wipe_method(self.engine, int(method))
    
    def set_verification_enabled(self, enabled: bool):
        """Enable or disable verification after wiping"""
        self.lib.set_verification_enabled(self.engine, 1 if enabled else 0)
    
    def set_overwrite_passes(self, passes: int):
        """Set number of overwrite passes"""
        self.lib.set_overwrite_passes(self.engine, passes)

class SecureWipeEngineAsync:
    """Async wrapper for SecureWipeEngine for GUI use"""
    
    def __init__(self):
        self.engine = SecureWipeEngine()
        self._wipe_thread = None
        self._wipe_result = None
        self._is_cancelled = False
    
    def detect_devices(self) -> List[DeviceInfo]:
        """Detect devices (synchronous)"""
        return self.engine.detect_devices()
    
    def analyze_device(self, device_path: str) -> Optional[DeviceInfo]:
        """Analyze device (synchronous)"""
        return self.engine.analyze_device(device_path)
    
    def start_wipe(self, device_path: str, progress_callback: Optional[ProgressCallback] = None):
        """Start wiping in a separate thread"""
        if self.is_wipe_in_progress():
            raise RuntimeError("Wipe already in progress")
        
        self._is_cancelled = False
        self._wipe_result = None
        
        def wipe_worker():
            try:
                self._wipe_result = self.engine.wipe_device(device_path, progress_callback)
            except Exception as e:
                self._wipe_result = WipeResult(
                    success=False,
                    total_time_seconds=0,
                    methods_used=[],
                    certificate_id="",
                    verification_hash="",
                    error_message=str(e),
                    certificate_path=""
                )
                if progress_callback:
                    progress_callback(WipeProgress(
                        status=WipeStatus.FAILED,
                        percentage=0,
                        bytes_wiped=0,
                        total_bytes=0,
                        time_elapsed_seconds=0,
                        time_remaining_seconds=0,
                        current_method=WipeMethod.PATTERN_OVERWRITE,
                        current_operation="Error",
                        error_message=str(e)
                    ))
        
        self._wipe_thread = threading.Thread(target=wipe_worker, daemon=True)
        self._wipe_thread.start()
    
    def cancel_wipe(self):
        """Cancel ongoing wipe"""
        self._is_cancelled = True
        self.engine.cancel_wipe()
    
    def is_wipe_in_progress(self) -> bool:
        """Check if wipe is in progress"""
        return self._wipe_thread is not None and self._wipe_thread.is_alive()
    
    def get_wipe_result(self) -> Optional[WipeResult]:
        """Get wipe result (None if still in progress)"""
        if self.is_wipe_in_progress():
            return None
        return self._wipe_result
    
    def wait_for_completion(self, timeout: Optional[float] = None) -> bool:
        """Wait for wipe to complete"""
        if self._wipe_thread:
            self._wipe_thread.join(timeout)
            return not self._wipe_thread.is_alive()
        return True
    
    def set_wipe_method(self, method: WipeMethod):
        """Set wipe method"""
        self.engine.set_wipe_method(method)
    
    def set_verification_enabled(self, enabled: bool):
        """Set verification enabled"""
        self.engine.set_verification_enabled(enabled)
    
    def set_overwrite_passes(self, passes: int):
        """Set overwrite passes"""
        self.engine.set_overwrite_passes(passes)

# Example usage
if __name__ == "__main__":
    def progress_handler(progress: WipeProgress):
        print(f"Status: {progress.status_name}, Progress: {progress.percentage:.1f}%, Operation: {progress.current_operation}")
    
    try:
        engine = SecureWipeEngineAsync()
        
        print("Detecting devices...")
        devices = engine.detect_devices()
        
        for device in devices:
            print(f"Device: {device.path} ({device.type_name}) - {device.size_gb:.1f} GB")
            print(f"  Model: {device.model}, Serial: {device.serial}")
            print(f"  Supports: Secure Erase={device.supports_secure_erase}, Crypto Erase={device.supports_crypto_erase}")
            print()
        
        if devices and len(sys.argv) > 1 and sys.argv[1] == "--test-wipe":
            device = devices[0]
            print(f"Starting wipe of {device.path}...")
            engine.start_wipe(device.path, progress_handler)
            
            # Wait for completion
            while engine.is_wipe_in_progress():
                time.sleep(1)
            
            result = engine.get_wipe_result()
            print(f"Wipe result: {'Success' if result else 'Failed'}")
    
    except Exception as e:
        print(f"Error: {e}")
