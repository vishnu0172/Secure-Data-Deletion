#!/usr/bin/env python3
"""
Mock wipe test to simulate a complete wipe process
"""

import sys
import os
import time
import random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'src', 'gui'))
from secure_wipe_bridge import SecureWipeEngineAsync, WipeProgress, WipeStatus, WipeMethod

def mock_wipe_simulation(device_path, progress_callback):
    """Simulate a complete wipe process"""
    print(f"\n[MOCK] Starting simulated wipe of {device_path}")
    
    stages = [
        (WipeStatus.INITIALIZING, "Initializing wipe process", 0, 5),
        (WipeStatus.ANALYZING_DEVICE, "Analyzing device", 5, 10),
        (WipeStatus.REMOVING_PROTECTIONS, "Removing HPA/DCO protections", 10, 15),
        (WipeStatus.WIPING, "Performing secure wipe pass 1", 15, 40),
        (WipeStatus.WIPING, "Performing secure wipe pass 2", 40, 65),
        (WipeStatus.WIPING, "Performing secure wipe pass 3", 65, 85),
        (WipeStatus.VERIFYING, "Verifying wipe completion", 85, 95),
        (WipeStatus.COMPLETED, "Generating certificate", 95, 100),
    ]
    
    total_bytes = 28900000000  # 28.9 GB
    
    for status, operation, start_pct, end_pct in stages:
        steps = 10
        for i in range(steps):
            progress = start_pct + (end_pct - start_pct) * i / steps
            bytes_wiped = int(total_bytes * progress / 100)
            
            wipe_progress = WipeProgress(
                status=status,
                percentage=progress,
                bytes_wiped=bytes_wiped,
                total_bytes=total_bytes,
                time_elapsed_seconds=int(progress * 2),  # Simulate 200 seconds total
                time_remaining_seconds=int((100 - progress) * 2),
                current_method=WipeMethod.PATTERN_OVERWRITE,
                current_operation=operation,
                error_message=""
            )
            
            if progress_callback:
                progress_callback(wipe_progress)
            
            print(f"[MOCK] {operation}: {progress:.1f}%")
            time.sleep(0.5)  # Simulate work
    
    # Final 100% progress
    final_progress = WipeProgress(
        status=WipeStatus.COMPLETED,
        percentage=100.0,
        bytes_wiped=total_bytes,
        total_bytes=total_bytes,
        time_elapsed_seconds=200,
        time_remaining_seconds=0,
        current_method=WipeMethod.PATTERN_OVERWRITE,
        current_operation="Wipe completed successfully",
        error_message=""
    )
    
    if progress_callback:
        progress_callback(final_progress)
    
    print(f"[MOCK] Wipe completed successfully!")

def main():
    print("Mock Wipe Test")
    print("-" * 40)
    
    _is_admin = (os.geteuid() == 0) if hasattr(os, 'geteuid') else (os.name == 'nt' and __import__('ctypes').windll.shell32.IsUserAnAdmin() != 0)
    if not _is_admin:
        print("WARNING: Not running as root. This is just a simulation.")
    
    # Detect devices
    try:
        engine = SecureWipeEngineAsync()
        devices = engine.detect_devices()
        
        if not devices:
            print("No devices found!")
            return 1
        
        print(f"Found {len(devices)} device(s)")
        device = devices[0]
        print(f"Using device: {device.path} ({device.type_name}, {device.size_gb:.1f} GB)")
        
        # Simulate wipe
        print("\nStarting mock wipe simulation...")
        
        def progress_handler(progress):
            bar_length = 40
            filled = int(bar_length * progress.percentage / 100)
            bar = '█' * filled + '░' * (bar_length - filled)
            print(f"\r[{bar}] {progress.percentage:.1f}% - {progress.current_operation}", end='', flush=True)
            if progress.percentage >= 100:
                print()  # New line at completion
        
        # Run the mock simulation
        mock_wipe_simulation(device.path, progress_handler)
        
        print("\nMock test completed successfully!")
        print("\nNote: This was a simulation. No actual data was wiped.")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
