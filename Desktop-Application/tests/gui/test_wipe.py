#!/usr/bin/env python3
"""
Test script for USB device wiping functionality
"""

import sys
import os
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'src', 'gui'))
from secure_wipe_bridge_patched import SecureWipeEngineAsync, WipeProgress, WipeStatus

def progress_callback(progress: WipeProgress):
    """Progress callback function"""
    print(f"Progress: {progress.percentage:.1f}% - {progress.current_operation}")
    if progress.error_message:
        print(f"Error: {progress.error_message}")

def main():
    if len(sys.argv) != 2:
        print("Usage: sudo python3 test_wipe.py /dev/sdX")
        print("WARNING: This will PERMANENTLY wipe the specified device!")
        return 1
    
    device_path = sys.argv[1]
    
    # Confirm with user
    response = input(f"⚠️  WARNING: This will PERMANENTLY destroy all data on {device_path}!\nType 'YES' to continue: ")
    if response != 'YES':
        print("Operation cancelled.")
        return 0
    
    print(f"Starting secure wipe of {device_path}...")
    
    # Initialize engine
    engine = SecureWipeEngineAsync()
    
    try:
        # Start wipe
        engine.start_wipe(device_path, progress_callback)
        
        # Wait for completion
        while engine.is_wipe_in_progress():
            time.sleep(1)
        
        # Get result
        result = engine.get_wipe_result()
        
        if result.success:
            print(f"✅ Wipe completed successfully!")
            print(f"Time taken: {result.total_time_seconds} seconds")
            print(f"Certificate ID: {result.certificate_id}")
            print(f"Methods used: {[m.name for m in result.methods_used]}")
        else:
            print(f"❌ Wipe failed: {result.error_message}")
            return 1
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    import os
    _is_admin = (os.geteuid() == 0) if hasattr(os, 'geteuid') else (os.name == 'nt' and __import__('ctypes').windll.shell32.IsUserAnAdmin() != 0)
    if not _is_admin:
        print("This script requires root privileges. Please run with sudo.")
        sys.exit(1)
    
    sys.exit(main())