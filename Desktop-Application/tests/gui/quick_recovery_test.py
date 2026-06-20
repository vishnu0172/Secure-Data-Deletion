#!/usr/bin/env python3
"""
Quick Recovery Test for USB Drive
This script performs a quick test to demonstrate data recovery capabilities
before and after secure wiping.
"""

import os
import sys
import subprocess
import time

def create_test_file(device_path):
    """Create a simple test file on the device"""
    print("📁 Creating test file...")
    
    # Mount the device
    mount_point = "/mnt/quick_test"
    os.makedirs(mount_point, exist_ok=True)
    
    try:
        # Format with FAT32 for compatibility
        subprocess.run(f"sudo mkfs.vfat -F 32 {device_path}", shell=True, check=True)
        subprocess.run(f"sudo mount {device_path} {mount_point}", shell=True, check=True)
        
        # Create a recognizable test file
        test_content = "SECRET_DATA_SHOULD_NOT_BE_RECOVERABLE_AFTER_SECURE_WIPE" * 100
        with open(f"{mount_point}/secret_test.txt", "w") as f:
            f.write(test_content)
        
        # Create a fake image with recognizable header
        img_content = b"\xFF\xD8\xFF\xE0\x00\x10JFIF" + b"FAKE_PHOTO_DATA" * 1000
        with open(f"{mount_point}/photo.jpg", "wb") as f:
            f.write(img_content)
        
        subprocess.run("sync", shell=True)
        subprocess.run(f"sudo umount {mount_point}", shell=True, check=True)
        
        print("✅ Test files created successfully")
        return True
        
    except Exception as e:
        print(f"❌ Failed to create test files: {e}")
        try:
            subprocess.run(f"sudo umount {mount_point}", shell=True, check=False)
        except:
            pass
        return False

def test_recovery_after_format(device_path):
    """Test recovery after normal format"""
    print("\n🔄 Testing recovery after normal format...")
    
    # Normal format
    try:
        subprocess.run(f"sudo mkfs.vfat -F 32 {device_path}", shell=True, check=True)
        print("✅ Normal format completed")
    except Exception as e:
        print(f"❌ Format failed: {e}")
        return
    
    # Try to recover with strings command (simple approach)
    print("🔍 Searching for recoverable data...")
    try:
        result = subprocess.run(f"sudo strings {device_path} | grep -i 'SECRET_DATA_SHOULD_NOT_BE_RECOVERABLE'", 
                              shell=True, capture_output=True, text=True)
        if result.stdout.strip():
            print("⚠️  FOUND recoverable secret data after normal format!")
            print(f"   Found: {len(result.stdout.strip().split())} instances")
        else:
            print("✅ No obvious secret data found (but might still be recoverable with advanced tools)")
    except Exception as e:
        print(f"❌ Recovery test failed: {e}")

def test_recovery_after_secure_wipe(device_path):
    """Test recovery after secure wipe"""
    print("\n🔒 Testing recovery after secure wipe...")
    
    # Use our secure wipe
    try:
        from secure_wipe_bridge_patched import SecureWipeEngineAsync
        
        def progress_callback(progress):
            if int(progress.percentage) % 20 == 0:  # Print every 20%
                print(f"  Progress: {progress.percentage:.0f}% - {progress.current_operation}")
        
        engine = SecureWipeEngineAsync()
        print("  Starting secure wipe...")
        engine.start_wipe(device_path, progress_callback)
        
        while engine.is_wipe_in_progress():
            time.sleep(1)
        
        result = engine.get_wipe_result()
        if result.success:
            print("✅ Secure wipe completed successfully")
        else:
            print(f"❌ Secure wipe failed: {result.error_message}")
            return
            
    except Exception as e:
        print(f"❌ Secure wipe error: {e}")
        return
    
    # Try to recover data after secure wipe
    print("🔍 Searching for recoverable data after secure wipe...")
    try:
        result = subprocess.run(f"sudo strings {device_path} | grep -i 'SECRET_DATA_SHOULD_NOT_BE_RECOVERABLE'", 
                              shell=True, capture_output=True, text=True)
        if result.stdout.strip():
            print("⚠️  WARNING: Some secret data might still be recoverable!")
            print(f"   Found: {len(result.stdout.strip().split())} instances")
        else:
            print("✅ No secret data found - secure wipe appears effective!")
    except Exception as e:
        print(f"❌ Recovery test failed: {e}")

def main():
    if len(sys.argv) != 2:
        print("Usage: sudo python3 quick_recovery_test.py /dev/sdX")
        print("This performs a quick validation of secure wipe effectiveness")
        return 1
    
    device_path = sys.argv[1]
    
    if not os.path.exists(device_path):
        print(f"❌ Device {device_path} does not exist")
        return 1
    
    print(f"⚠️  WARNING: This will test data recovery on {device_path}")
    print("This will destroy any existing data on the device!")
    response = input("Type 'YES' to continue: ")
    if response != 'YES':
        print("Test cancelled.")
        return 0
    
    print(f"\n🚀 Quick recovery validation test on {device_path}...")
    
    # Test 1: Recovery after normal format
    if create_test_file(device_path):
        test_recovery_after_format(device_path)
    
    # Test 2: Recovery after secure wipe
    if create_test_file(device_path):
        test_recovery_after_secure_wipe(device_path)
    
    print("\n" + "="*50)
    print("🎯 QUICK TEST SUMMARY")
    print("="*50)
    print("This quick test demonstrates the difference between:")
    print("1. Normal format - data often remains recoverable")
    print("2. Secure wipe - data should be much harder to recover")
    print("\nFor comprehensive validation, run:")
    print("sudo python3 validate_secure_wipe.py /dev/sdX")
    print("="*50)
    
    return 0

if __name__ == "__main__":
    _is_admin = (os.geteuid() == 0) if hasattr(os, 'geteuid') else (os.name == 'nt' and __import__('ctypes').windll.shell32.IsUserAnAdmin() != 0)
    if not _is_admin:
        print("This script requires root privileges. Please run with sudo.")
        sys.exit(1)
    
    sys.exit(main())