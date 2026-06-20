#!/usr/bin/env python3
"""
Test script to check device detection independently
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'src', 'gui'))
from secure_wipe_bridge import SecureWipeEngineAsync

def main():
    print("Testing device detection...")
    
    # Check if running as root/admin
    is_admin = False
    if hasattr(os, 'geteuid'):
        is_admin = os.geteuid() == 0
    elif os.name == 'nt':
        try:
            import ctypes
            is_admin = ctypes.windll.shell32.IsUserAnAdmin() != 0
        except Exception:
            pass
    if not is_admin:
        print("WARNING: Not running as root/admin. Some features may not work.")
    
    try:
        # Create engine
        engine = SecureWipeEngineAsync()
        print("Engine created successfully")
        
        # Detect devices
        print("\nDetecting devices...")
        devices = engine.detect_devices()
        
        if not devices:
            print("No devices found!")
        else:
            print(f"Found {len(devices)} device(s):\n")
            
            for i, device in enumerate(devices, 1):
                print(f"Device {i}:")
                print(f"  Path: {device.path}")
                print(f"  Type: {device.type_name}")
                print(f"  Size: {device.size_gb:.1f} GB")
                print(f"  Model: {device.model}")
                print(f"  Serial: {device.serial}")
                print(f"  Interface: {device.interface}")
                print(f"  Supports Secure Erase: {device.supports_secure_erase}")
                print(f"  Supports Crypto Erase: {device.supports_crypto_erase}")
                print()
    
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
