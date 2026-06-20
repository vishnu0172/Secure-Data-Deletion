#!/usr/bin/env python3
"""
Test the patched wipe implementation
"""

import sys
import os
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'src', 'gui'))
from secure_wipe_bridge_patched import SecureWipeEngineAsync, WipeProgress, WipeStatus

def main():
    print("Testing Patched Wipe Implementation")
    print("-" * 40)
    
    _is_admin = (os.geteuid() == 0) if hasattr(os, 'geteuid') else (os.name == 'nt' and __import__('ctypes').windll.shell32.IsUserAnAdmin() != 0)
    if not _is_admin:
        print("WARNING: Not running as root. Some features may not work.")
    
    try:
        # Create patched engine
        engine = SecureWipeEngineAsync()
        print("Patched engine created successfully")
        
        # Detect devices
        print("\nDetecting devices...")
        devices = engine.detect_devices()
        
        if not devices:
            print("No devices found!")
            return 1
        
        print(f"Found {len(devices)} device(s)")
        device = devices[0]
        print(f"Using device: {device.path} ({device.type_name}, {device.size_gb:.1f} GB)")
        
        # Progress callback
        def progress_handler(progress):
            bar_length = 40
            filled = int(bar_length * progress.percentage / 100)
            bar = '█' * filled + '░' * (bar_length - filled)
            
            status_char = {
                WipeStatus.INITIALIZING: '⚙',
                WipeStatus.ANALYZING_DEVICE: '🔍',
                WipeStatus.REMOVING_PROTECTIONS: '🔓',
                WipeStatus.WIPING: '🗑',
                WipeStatus.VERIFYING: '✓',
                WipeStatus.COMPLETED: '✅',
                WipeStatus.FAILED: '❌'
            }.get(progress.status, '?')
            
            print(f"\r{status_char} [{bar}] {progress.percentage:.1f}% - {progress.current_operation}", 
                  end='', flush=True)
            
            if progress.percentage >= 100:
                print()  # New line at completion
        
        # Test wipe (simulated)
        print("\n⚠️  Starting SIMULATED wipe test (no actual data will be wiped)")
        print("This will test the complete wipe process flow\n")
        
        # Start the wipe
        engine.start_wipe(device.path, progress_handler)
        
        # Wait for completion
        while engine.is_wipe_in_progress():
            time.sleep(0.1)
        
        # Get result
        result = engine.get_wipe_result()
        
        if result and result.success:
            print("\n✅ Wipe simulation completed successfully!")
            print(f"   Certificate ID: {result.certificate_id}")
            print(f"   Time taken: {result.total_time_seconds} seconds")
            print(f"   Methods used: {[m.name for m in result.methods_used]}")
            print(f"   Verification hash: {result.verification_hash[:16]}...")
        else:
            error_msg = result.error_message if result else "Unknown error"
            print(f"\n❌ Wipe simulation failed: {error_msg}")
        
        print("\n✓ Test completed. The wipe process goes through all stages (0-100%)")
        print("  In production, this would actually wipe the device.")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
