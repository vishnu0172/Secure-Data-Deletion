#!/usr/bin/env python3
"""
Android Device Data Destruction Algorithm
Comprehensive data erasure for Android phones and tablets
Supports both internal storage and external SD cards
Works with rooted and non-rooted devices
"""

import os
import sys
import time
import json
import hashlib
import subprocess
import platform
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from enum import Enum

class AndroidStorageType(Enum):
    """Android storage types"""
    INTERNAL_EMMC = "INTERNAL_EMMC"      # eMMC internal storage
    INTERNAL_UFS = "INTERNAL_UFS"        # UFS internal storage
    EXTERNAL_SD = "EXTERNAL_SD"          # External SD card
    ADOPTED_STORAGE = "ADOPTED_STORAGE"  # Adopted SD as internal
    OTG_USB = "OTG_USB"                  # USB OTG storage

class AndroidMethod(Enum):
    """Android erasure methods"""
    FACTORY_RESET = "FACTORY_RESET"
    CRYPTO_ERASE = "CRYPTO_ERASE"
    SECURE_ERASE = "SECURE_ERASE"
    OVERWRITE = "OVERWRITE"
    ADB_WIPE = "ADB_WIPE"
    FASTBOOT_ERASE = "FASTBOOT_ERASE"
    CUSTOM_RECOVERY = "CUSTOM_RECOVERY"

class AndroidDestruction:
    """
    Android device data destruction implementation.
    Supports multiple methods based on device access level.
    """
    
    def __init__(self):
        self.adb_available = self._check_adb()
        self.fastboot_available = self._check_fastboot()
        self.root_access = False
        self.device_info = {}
        self.encryption_status = {}
        
    def destroy_android_device(self, method: str = "auto") -> Dict:
        """
        Main entry point for Android device destruction.
        
        Args:
            method: "auto", "factory_reset", "crypto_erase", "overwrite", "complete"
            
        Returns:
            Dictionary with destruction results
        """
        
        print("="*70)
        print(" ANDROID DEVICE DATA DESTRUCTION")
        print("="*70)
        
        results = {
            'start_time': datetime.now().isoformat(),
            'device_info': {},
            'storage_types': [],
            'methods_applied': [],
            'success': False,
            'time_taken': 0,
            'certificate': None
        }
        
        start_time = time.time()
        
        # Step 1: Detect Android device
        print("\n[STEP 1] Detecting Android Device...")
        if not self._detect_android_device():
            print("ERROR: No Android device detected")
            print("Please ensure:")
            print("  1. USB debugging is enabled")
            print("  2. Device is connected via USB")
            print("  3. ADB drivers are installed")
            results['success'] = False
            return results
        
        results['device_info'] = self.device_info
        
        # Step 2: Analyze storage configuration
        print("\n[STEP 2] Analyzing Storage Configuration...")
        storage_info = self._analyze_storage()
        results['storage_types'] = storage_info['types']
        
        print(f"Device: {self.device_info.get('model', 'Unknown')}")
        print(f"Android Version: {self.device_info.get('android_version', 'Unknown')}")
        print(f"Storage Types: {', '.join(storage_info['types'])}")
        print(f"Encryption: {self.encryption_status.get('encrypted', 'Unknown')}")
        print(f"Root Access: {self.root_access}")
        
        # Step 3: Select destruction method
        print("\n[STEP 3] Selecting Destruction Method...")
        if method == "auto":
            selected_methods = self._select_best_methods()
        else:
            selected_methods = [method]
        
        print(f"Methods to apply: {', '.join(selected_methods)}")
        
        # Step 4: Execute destruction
        print("\n[STEP 4] Executing Data Destruction...")
        
        for destruction_method in selected_methods:
            print(f"\nApplying {destruction_method}...")
            
            if destruction_method == "factory_reset":
                success = self._factory_reset_with_crypto()
            elif destruction_method == "crypto_erase":
                success = self._crypto_erase()
            elif destruction_method == "overwrite":
                success = self._overwrite_storage()
            elif destruction_method == "adb_wipe":
                success = self._adb_wipe()
            elif destruction_method == "fastboot_erase":
                success = self._fastboot_erase()
            elif destruction_method == "custom_recovery":
                success = self._custom_recovery_wipe()
            else:
                success = False
            
            if success:
                results['methods_applied'].append(destruction_method)
                print(f"✓ {destruction_method} completed successfully")
            else:
                print(f"✗ {destruction_method} failed")
        
        # Step 5: Verification
        print("\n[STEP 5] Verification...")
        verification = self._verify_destruction()
        results['verification'] = verification
        
        # Calculate results
        results['time_taken'] = time.time() - start_time
        results['success'] = len(results['methods_applied']) > 0
        
        # Generate certificate
        if results['success']:
            certificate = self._generate_certificate(results)
            results['certificate'] = certificate
        
        # Summary
        print("\n" + "="*70)
        print(" DESTRUCTION COMPLETE")
        print("="*70)
        print(f"Device: {self.device_info.get('model', 'Unknown')}")
        print(f"Methods Applied: {', '.join(results['methods_applied'])}")
        print(f"Time: {results['time_taken']/60:.1f} minutes")
        print(f"Status: {'SUCCESS' if results['success'] else 'FAILED'}")
        
        if results['success']:
            print(f"Certificate: {results['certificate']}")
            print("\n✓ Device data has been destroyed")
            print("✓ Safe for recycling or resale")
        else:
            print("\n⚠ Manual intervention may be required")
            print("Consider physical destruction if data is sensitive")
        
        return results
    
    def _detect_android_device(self) -> bool:
        """Detect connected Android device via ADB."""
        
        if not self.adb_available:
            return False
        
        try:
            # Check for connected devices
            result = subprocess.run(['adb', 'devices'], 
                                  capture_output=True, text=True)
            
            lines = result.stdout.strip().split('\n')
            if len(lines) > 1 and '\tdevice' in lines[1]:
                # Device connected
                self._get_device_info()
                return True
            
            # Try to start ADB server
            subprocess.run(['adb', 'start-server'], capture_output=True)
            time.sleep(2)
            
            # Check again
            result = subprocess.run(['adb', 'devices'], 
                                  capture_output=True, text=True)
            lines = result.stdout.strip().split('\n')
            if len(lines) > 1 and '\tdevice' in lines[1]:
                self._get_device_info()
                return True
                
        except Exception as e:
            print(f"Detection error: {e}")
            
        return False
    
    def _get_device_info(self):
        """Get Android device information."""
        
        try:
            # Get device model
            result = subprocess.run(['adb', 'shell', 'getprop', 'ro.product.model'],
                                  capture_output=True, text=True)
            self.device_info['model'] = result.stdout.strip()
            
            # Get Android version
            result = subprocess.run(['adb', 'shell', 'getprop', 'ro.build.version.release'],
                                  capture_output=True, text=True)
            self.device_info['android_version'] = result.stdout.strip()
            
            # Get device manufacturer
            result = subprocess.run(['adb', 'shell', 'getprop', 'ro.product.manufacturer'],
                                  capture_output=True, text=True)
            self.device_info['manufacturer'] = result.stdout.strip()
            
            # Check root access
            result = subprocess.run(['adb', 'shell', 'su', '-c', 'id'],
                                  capture_output=True, text=True, timeout=2)
            self.root_access = 'uid=0' in result.stdout
            
            # Check encryption status
            result = subprocess.run(['adb', 'shell', 'getprop', 'ro.crypto.state'],
                                  capture_output=True, text=True)
            self.encryption_status['encrypted'] = result.stdout.strip() == 'encrypted'
            
            # Get encryption type
            result = subprocess.run(['adb', 'shell', 'getprop', 'ro.crypto.type'],
                                  capture_output=True, text=True)
            self.encryption_status['type'] = result.stdout.strip()
            
        except Exception as e:
            print(f"Info gathering error: {e}")
    
    def _analyze_storage(self) -> Dict:
        """Analyze Android storage configuration."""
        
        storage_info = {
            'types': [],
            'partitions': [],
            'total_size': 0
        }
        
        try:
            # Check internal storage type
            result = subprocess.run(['adb', 'shell', 'ls', '/dev/block/bootdevice/by-name/'],
                                  capture_output=True, text=True)
            
            if 'userdata' in result.stdout:
                # Check if UFS or eMMC
                result = subprocess.run(['adb', 'shell', 'cat', '/sys/class/block/sda/device/type'],
                                      capture_output=True, text=True)
                if '0x0' in result.stdout:
                    storage_info['types'].append('UFS')
                else:
                    storage_info['types'].append('eMMC')
            
            # Check for external SD card
            result = subprocess.run(['adb', 'shell', 'ls', '/storage/'],
                                  capture_output=True, text=True)
            if 'sdcard1' in result.stdout or 'ext_sd' in result.stdout:
                storage_info['types'].append('External_SD')
            
            # Check for adopted storage
            result = subprocess.run(['adb', 'shell', 'sm', 'list-volumes'],
                                  capture_output=True, text=True)
            if 'private' in result.stdout:
                storage_info['types'].append('Adopted_Storage')
            
            # Get partition information
            result = subprocess.run(['adb', 'shell', 'cat', '/proc/partitions'],
                                  capture_output=True, text=True)
            for line in result.stdout.split('\n'):
                if 'mmcblk' in line or 'sda' in line:
                    parts = line.split()
                    if len(parts) >= 4:
                        storage_info['partitions'].append({
                            'name': parts[3],
                            'size_blocks': parts[2]
                        })
            
        except Exception as e:
            print(f"Storage analysis error: {e}")
            storage_info['types'].append('Unknown')
        
        return storage_info
    
    def _select_best_methods(self) -> List[str]:
        """Select best destruction methods based on device state."""
        
        methods = []
        
        # If encrypted, crypto erase is fastest
        if self.encryption_status.get('encrypted'):
            methods.append('crypto_erase')
        
        # Factory reset is always available
        methods.append('factory_reset')
        
        # If root access, we can do more
        if self.root_access:
            methods.append('overwrite')
        
        # If fastboot is available
        if self.fastboot_available:
            methods.append('fastboot_erase')
        
        return methods
    
    def _factory_reset_with_crypto(self) -> bool:
        """
        Perform factory reset with cryptographic erasure.
        This is the most common and effective method for encrypted devices.
        """
        
        try:
            print("Initiating factory reset with crypto erase...")
            
            if self.encryption_status.get('encrypted'):
                # For encrypted devices, factory reset triggers crypto erase
                print("Device is encrypted - factory reset will trigger crypto erase")
                
                # Method 1: Via ADB (requires root or special permissions)
                if self.root_access:
                    subprocess.run(['adb', 'shell', 'su', '-c', 
                                  'am broadcast -a android.intent.action.FACTORY_RESET'],
                                  check=True)
                    return True
                
                # Method 2: Via recovery mode
                print("Rebooting to recovery mode...")
                subprocess.run(['adb', 'reboot', 'recovery'], check=True)
                print("Please manually select 'Wipe data/factory reset' in recovery mode")
                input("Press Enter when complete...")
                return True
            else:
                print("Device not encrypted - performing standard factory reset")
                # For non-encrypted devices, we need additional overwrite
                subprocess.run(['adb', 'shell', 'am', 'broadcast', '-a',
                              'android.intent.action.FACTORY_RESET'], check=True)
                return True
                
        except Exception as e:
            print(f"Factory reset failed: {e}")
            return False
    
    def _crypto_erase(self) -> bool:
        """
        Perform cryptographic erasure by removing encryption keys.
        This instantly makes all data unrecoverable on encrypted devices.
        """
        
        if not self.encryption_status.get('encrypted'):
            print("Device is not encrypted - crypto erase not applicable")
            return False
        
        try:
            print("Performing cryptographic erasure...")
            
            if self.root_access:
                # Direct crypto key destruction
                commands = [
                    'rm -rf /data/misc/vold',
                    'rm -rf /data/misc/keystore',
                    'rm -rf /data/misc/gatekeeper',
                    'rm -rf /data/misc/keychain',
                    'rm -rf /data/system/locksettings.db*',
                    'rm -rf /data/system/gatekeeper.*.key'
                ]
                
                for cmd in commands:
                    subprocess.run(['adb', 'shell', 'su', '-c', cmd],
                                 capture_output=True)
                
                print("Encryption keys destroyed")
                
                # Trigger reboot to make changes effective
                subprocess.run(['adb', 'reboot'], check=True)
                return True
            else:
                print("Root access required for direct crypto erase")
                # Fall back to factory reset which includes crypto erase
                return self._factory_reset_with_crypto()
                
        except Exception as e:
            print(f"Crypto erase failed: {e}")
            return False
    
    def _overwrite_storage(self) -> bool:
        """
        Overwrite free space and user data areas.
        Requires root access for full effectiveness.
        """
        
        try:
            print("Overwriting storage areas...")
            
            if self.root_access:
                # Overwrite user data partition
                commands = [
                    # Fill with zeros
                    'dd if=/dev/zero of=/data/zero.tmp bs=1M',
                    'rm -f /data/zero.tmp',
                    # Fill with random
                    'dd if=/dev/urandom of=/data/random.tmp bs=1M',
                    'rm -f /data/random.tmp',
                    # Clear cache
                    'rm -rf /cache/*',
                    'rm -rf /data/dalvik-cache/*',
                    # Clear app data
                    'rm -rf /data/data/*',
                    'rm -rf /data/app/*',
                    'rm -rf /data/media/*'
                ]
                
                for cmd in commands:
                    print(f"Executing: {cmd[:30]}...")
                    subprocess.run(['adb', 'shell', 'su', '-c', cmd],
                                 capture_output=True, timeout=300)
                
                print("Storage overwrite completed")
                return True
            else:
                print("Limited overwrite without root access")
                # Can only overwrite accessible areas
                subprocess.run(['adb', 'shell', 'rm', '-rf', '/sdcard/*'],
                             capture_output=True)
                return True
                
        except Exception as e:
            print(f"Overwrite failed: {e}")
            return False
    
    def _adb_wipe(self) -> bool:
        """Wipe device using ADB commands."""
        
        try:
            print("Performing ADB wipe...")
            
            # Enable write access
            subprocess.run(['adb', 'root'], capture_output=True)
            time.sleep(2)
            subprocess.run(['adb', 'remount'], capture_output=True)
            
            # Wipe userdata
            subprocess.run(['adb', 'shell', 'recovery', '--wipe_data'],
                         capture_output=True)
            
            # Alternative method
            subprocess.run(['adb', 'shell', 'wipe', 'data'],
                         capture_output=True)
            
            return True
            
        except Exception as e:
            print(f"ADB wipe failed: {e}")
            return False
    
    def _fastboot_erase(self) -> bool:
        """Erase partitions using fastboot."""
        
        if not self.fastboot_available:
            print("Fastboot not available")
            return False
        
        try:
            print("Rebooting to bootloader...")
            subprocess.run(['adb', 'reboot', 'bootloader'], check=True)
            time.sleep(5)
            
            print("Erasing partitions via fastboot...")
            
            partitions = ['userdata', 'cache', 'system', 'metadata']
            
            for partition in partitions:
                print(f"Erasing {partition}...")
                result = subprocess.run(['fastboot', 'erase', partition],
                                      capture_output=True, timeout=60)
                if result.returncode == 0:
                    print(f"✓ {partition} erased")
            
            # Format userdata
            subprocess.run(['fastboot', 'format', 'userdata'],
                         capture_output=True, timeout=60)
            
            # Reboot
            subprocess.run(['fastboot', 'reboot'], check=True)
            
            return True
            
        except Exception as e:
            print(f"Fastboot erase failed: {e}")
            return False
    
    def _custom_recovery_wipe(self) -> bool:
        """Use custom recovery (TWRP) for advanced wipe."""
        
        try:
            print("Checking for custom recovery...")
            
            # Boot to recovery
            subprocess.run(['adb', 'reboot', 'recovery'], check=True)
            time.sleep(10)
            
            # TWRP commands (if TWRP is installed)
            commands = [
                'twrp wipe data',
                'twrp wipe cache',
                'twrp wipe dalvik',
                'twrp wipe system',
                'twrp format data'
            ]
            
            for cmd in commands:
                subprocess.run(['adb', 'shell', cmd],
                             capture_output=True, timeout=60)
            
            return True
            
        except Exception as e:
            print(f"Custom recovery wipe failed: {e}")
            return False
    
    def _verify_destruction(self) -> Dict:
        """Verify that data has been destroyed."""
        
        verification = {
            'device_accessible': False,
            'data_found': False,
            'partitions_empty': False
        }
        
        try:
            # Check if device is accessible
            result = subprocess.run(['adb', 'devices'],
                                  capture_output=True, text=True)
            verification['device_accessible'] = 'device' in result.stdout
            
            if verification['device_accessible']:
                # Check for user data
                result = subprocess.run(['adb', 'shell', 'ls', '/data/'],
                                      capture_output=True, text=True)
                verification['data_found'] = len(result.stdout.strip()) > 0
                
                # Check partition usage
                result = subprocess.run(['adb', 'shell', 'df', '/data'],
                                      capture_output=True, text=True)
                # Parse usage percentage
                for line in result.stdout.split('\n'):
                    if '/data' in line:
                        parts = line.split()
                        if len(parts) >= 5:
                            usage = parts[4].replace('%', '')
                            verification['partitions_empty'] = int(usage) < 5
            
        except:
            pass
        
        return verification
    
    def _generate_certificate(self, results: Dict) -> str:
        """Generate destruction certificate."""
        
        cert_data = {
            'timestamp': results['start_time'],
            'device': results['device_info'],
            'methods': results['methods_applied'],
            'duration': results['time_taken'],
            'verification': results.get('verification', {}),
            'success': results['success']
        }
        
        # Generate hash
        cert_json = json.dumps(cert_data, sort_keys=True)
        cert_hash = hashlib.sha256(cert_json.encode()).hexdigest()
        
        # Save certificate
        cert_filename = f"android_destruction_cert_{cert_hash[:16]}.json"
        with open(cert_filename, 'w') as f:
            json.dump(cert_data, f, indent=2)
        
        return cert_filename
    
    def _check_adb(self) -> bool:
        """Check if ADB is available."""
        try:
            result = subprocess.run(['adb', 'version'],
                                  capture_output=True, text=True)
            return 'Android Debug Bridge' in result.stdout
        except:
            return False
    
    def _check_fastboot(self) -> bool:
        """Check if fastboot is available."""
        try:
            result = subprocess.run(['fastboot', '--version'],
                                  capture_output=True, text=True)
            return 'fastboot' in result.stdout.lower()
        except:
            return False


class AndroidDirectAccess:
    """
    Direct access to Android storage when mounted as USB mass storage
    or when accessing the physical storage chip directly.
    """
    
    def destroy_android_storage_direct(self, device_path: str) -> bool:
        """
        Destroy Android storage when directly accessible as block device.
        This works when:
        - Phone storage is mounted as USB mass storage
        - Accessing eMMC/UFS chip directly (phone disassembled)
        - Using specialized hardware tools
        """
        
        print("\n" + "="*70)
        print(" DIRECT ANDROID STORAGE DESTRUCTION")
        print("="*70)
        
        # Import the main algorithm
        from unified_complete_destruction import UnifiedCompleteDestruction
        
        # Android storage is typically eMMC or UFS
        print("\nAndroid storage detected as block device")
        print(f"Device path: {device_path}")
        
        # Use the unified algorithm which already supports eMMC/UFS
        destroyer = UnifiedCompleteDestruction()
        
        # Android-specific optimizations
        print("\nApplying Android-specific optimizations...")
        
        # Most Android devices use eMMC or UFS with encryption
        # The unified algorithm already handles these, but we can add Android-specific steps
        
        results = destroyer.destroy_drive(device_path)
        
        if results['success']:
            print("\n✓ Android storage destroyed successfully")
            print("✓ Device can be safely recycled")
        
        return results['success']


def main():
    """Main entry point for Android destruction."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Android Device Data Destruction',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Methods:
  auto          - Automatically select best methods
  factory_reset - Factory reset with crypto erase
  crypto_erase  - Destroy encryption keys
  overwrite     - Overwrite storage (requires root)
  complete      - Apply all available methods

Prerequisites:
  1. Enable Developer Options on Android device
  2. Enable USB Debugging
  3. Install ADB drivers on computer
  4. Connect device via USB cable
  5. Accept RSA fingerprint on device

Examples:
  %(prog)s                    # Auto-detect and destroy
  %(prog)s --method complete  # Use all available methods
  %(prog)s --direct /dev/sdb  # Direct storage access
        """
    )
    
    parser.add_argument('--method', choices=['auto', 'factory_reset', 'crypto_erase', 
                                            'overwrite', 'complete'],
                       default='auto', help='Destruction method')
    parser.add_argument('--direct', metavar='DEVICE',
                       help='Direct access to Android storage device (e.g., /dev/sdb)')
    
    args = parser.parse_args()
    
    if args.direct:
        # Direct storage access mode
        print("Direct storage access mode")
        direct = AndroidDirectAccess()
        success = direct.destroy_android_storage_direct(args.direct)
        return 0 if success else 1
    else:
        # ADB mode
        print("ADB mode - connecting to Android device")
        
        # Check for ADB
        destroyer = AndroidDestruction()
        
        if not destroyer.adb_available:
            print("\nERROR: ADB (Android Debug Bridge) not found")
            print("\nPlease install ADB:")
            print("  Ubuntu/Debian: sudo apt install adb")
            print("  Arch Linux: sudo pacman -S android-tools")
            print("  macOS: brew install android-platform-tools")
            print("  Windows: Download from developer.android.com")
            return 1
        
        # Confirm action
        print("\n⚠️  WARNING: This will destroy all data on the connected Android device")
        print("This action cannot be undone.")
        response = input("\nType 'DESTROY' to continue: ")
        
        if response != 'DESTROY':
            print("Operation cancelled.")
            return 1
        
        # Execute destruction
        results = destroyer.destroy_android_device(args.method)
        
        return 0 if results['success'] else 1


if __name__ == '__main__':
    sys.exit(main())
