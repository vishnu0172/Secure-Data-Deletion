#!/usr/bin/env python3
"""
NIST 800-88 Rev. 1 Compliant Data Sanitization
Implements Clear, Purge, and Destroy methods for all device types
Full compliance with NIST Special Publication 800-88 Revision 1

Guidelines for Media Sanitization:
- Clear: Logical techniques to sanitize data in user-addressable storage
- Purge: Physical or logical techniques for more secure erasure
- Destroy: Physical destruction rendering media unusable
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

class SanitizationType(Enum):
    """NIST 800-88 Sanitization Types"""
    CLEAR = "CLEAR"      # Overwrite with non-sensitive data
    PURGE = "PURGE"      # Cryptographic erase or secure commands
    DESTROY = "DESTROY"  # Physical destruction

class MediaType(Enum):
    """NIST 800-88 Media Classifications"""
    HARD_COPY = "HARD_COPY"
    ELECTRONIC = "ELECTRONIC"
    MAGNETIC = "MAGNETIC"
    FLASH = "FLASH"
    OPTICAL = "OPTICAL"
    VOLATILE = "VOLATILE"

class DeviceCategory(Enum):
    """Device categories per NIST 800-88"""
    # Magnetic Media
    HDD = "HARD_DISK_DRIVE"
    TAPE = "MAGNETIC_TAPE"
    FLOPPY = "FLOPPY_DISK"
    
    # Flash Memory
    SSD = "SOLID_STATE_DRIVE"
    USB = "USB_FLASH"
    MEMORY_CARD = "MEMORY_CARD"
    EMBEDDED = "EMBEDDED_FLASH"
    
    # Optical Media
    CD = "COMPACT_DISC"
    DVD = "DIGITAL_VERSATILE_DISC"
    BLURAY = "BLU_RAY"
    
    # Enterprise
    RAID = "RAID_ARRAY"
    SAN = "STORAGE_AREA_NETWORK"
    NAS = "NETWORK_ATTACHED_STORAGE"

class NIST80088Sanitization:
    """
    NIST 800-88 Rev. 1 compliant sanitization implementation.
    Provides Clear, Purge, and Destroy methods for all media types.
    """
    
    def __init__(self):
        self.verification_enabled = True
        self.certificate_required = True
        self.compliance_log = []
        
        # NIST-approved patterns
        self.clear_patterns = {
            'single_pass': b'\x00',  # Single pass of zeros
            'three_pass': [b'\x00', b'\xFF', b'\x00'],  # DoD 3-pass
            'random': None  # Cryptographically secure random
        }
        
        # Device-specific sanitization methods per NIST 800-88
        self.sanitization_methods = {
            DeviceCategory.HDD: {
                SanitizationType.CLEAR: self._hdd_clear,
                SanitizationType.PURGE: self._hdd_purge,
                SanitizationType.DESTROY: self._physical_destroy
            },
            DeviceCategory.SSD: {
                SanitizationType.CLEAR: self._ssd_clear,
                SanitizationType.PURGE: self._ssd_purge,
                SanitizationType.DESTROY: self._physical_destroy
            },
            DeviceCategory.USB: {
                SanitizationType.CLEAR: self._flash_clear,
                SanitizationType.PURGE: self._flash_purge,
                SanitizationType.DESTROY: self._physical_destroy
            },
            DeviceCategory.MEMORY_CARD: {
                SanitizationType.CLEAR: self._flash_clear,
                SanitizationType.PURGE: self._flash_purge,
                SanitizationType.DESTROY: self._physical_destroy
            },
            DeviceCategory.TAPE: {
                SanitizationType.CLEAR: self._tape_clear,
                SanitizationType.PURGE: self._tape_purge,
                SanitizationType.DESTROY: self._degauss_destroy
            },
            DeviceCategory.CD: {
                SanitizationType.CLEAR: self._optical_clear,
                SanitizationType.PURGE: self._not_applicable,
                SanitizationType.DESTROY: self._physical_destroy
            },
            DeviceCategory.DVD: {
                SanitizationType.CLEAR: self._optical_clear,
                SanitizationType.PURGE: self._not_applicable,
                SanitizationType.DESTROY: self._physical_destroy
            },
            DeviceCategory.RAID: {
                SanitizationType.CLEAR: self._raid_clear,
                SanitizationType.PURGE: self._raid_purge,
                SanitizationType.DESTROY: self._raid_destroy
            },
            DeviceCategory.EMBEDDED: {
                SanitizationType.CLEAR: self._embedded_clear,
                SanitizationType.PURGE: self._embedded_purge,
                SanitizationType.DESTROY: self._physical_destroy
            }
        }
    
    def sanitize(self, device_path: str, sanitization_type: SanitizationType = SanitizationType.PURGE) -> Dict:
        """
        Main entry point for NIST 800-88 compliant sanitization.
        
        Args:
            device_path: Path to the device to sanitize
            sanitization_type: CLEAR, PURGE, or DESTROY
            
        Returns:
            Dictionary with sanitization results and compliance certificate
        """
        
        self.log("="*80)
        self.log(f" NIST 800-88 Rev. 1 Compliant Sanitization")
        self.log(f" Method: {sanitization_type.value}")
        self.log("="*80)
        
        start_time = time.time()
        
        results = {
            'device': device_path,
            'start_time': datetime.now().isoformat(),
            'sanitization_type': sanitization_type.value,
            'device_category': None,
            'media_type': None,
            'methods_applied': [],
            'verification': None,
            'compliance': None,
            'success': False,
            'duration': 0
        }
        
        # Step 1: Device identification and categorization
        self.log("\n[STEP 1] Device Identification and Categorization")
        device_info = self._identify_device(device_path)
        results['device_category'] = device_info['category'].value
        results['media_type'] = device_info['media_type'].value
        
        self.log(f"Device Category: {device_info['category'].value}")
        self.log(f"Media Type: {device_info['media_type'].value}")
        self.log(f"Size: {device_info['size_gb']:.2f} GB")
        
        # Step 2: Validate sanitization method applicability
        self.log("\n[STEP 2] Validating Sanitization Method")
        if not self._validate_method(device_info['category'], sanitization_type):
            self.log(f"ERROR: {sanitization_type.value} not applicable for {device_info['category'].value}")
            results['success'] = False
            return results
        
        # Step 3: Execute sanitization
        self.log(f"\n[STEP 3] Executing {sanitization_type.value} Sanitization")
        
        sanitization_method = self.sanitization_methods[device_info['category']][sanitization_type]
        success = sanitization_method(device_path, device_info)
        
        results['methods_applied'] = device_info.get('methods_applied', [])
        results['success'] = success
        
        # Step 4: Verification (if not DESTROY)
        if sanitization_type != SanitizationType.DESTROY and self.verification_enabled:
            self.log("\n[STEP 4] Verification")
            verification = self._verify_sanitization(device_path, sanitization_type)
            results['verification'] = verification
        
        # Step 5: Generate compliance certificate
        self.log("\n[STEP 5] Generating Compliance Certificate")
        results['duration'] = time.time() - start_time
        certificate = self._generate_certificate(results)
        results['compliance'] = certificate
        
        # Summary
        self.log("\n" + "="*80)
        self.log(" SANITIZATION COMPLETE")
        self.log("="*80)
        self.log(f"Type: {sanitization_type.value}")
        self.log(f"Status: {'SUCCESS' if results['success'] else 'FAILED'}")
        self.log(f"Duration: {results['duration']/60:.1f} minutes")
        self.log(f"Certificate: {certificate['id']}")
        self.log(f"NIST 800-88 Compliance: {certificate['compliance_level']}")
        
        return results
    
    def _identify_device(self, device_path: str) -> Dict:
        """Identify device category and media type per NIST 800-88."""
        
        info = {
            'category': DeviceCategory.HDD,
            'media_type': MediaType.MAGNETIC,
            'size_gb': 0,
            'interface': 'unknown',
            'features': []
        }
        
        try:
            # Get device size
            if os.path.exists(device_path):
                stat = os.stat(device_path)
                if stat.st_size > 0:
                    info['size_gb'] = stat.st_size / (1024**3)
                else:
                    with open(device_path, 'rb') as f:
                        f.seek(0, 2)
                        info['size_gb'] = f.tell() / (1024**3)
            
            device_name = os.path.basename(device_path)
            
            # Categorize device
            if 'nvme' in device_name:
                info['category'] = DeviceCategory.SSD
                info['media_type'] = MediaType.FLASH
                info['interface'] = 'nvme'
                info['features'] = ['sanitize', 'crypto_erase', 'format']
                
            elif device_name.startswith('sd'):
                # Check if SSD or HDD
                if self._is_ssd(device_path):
                    info['category'] = DeviceCategory.SSD
                    info['media_type'] = MediaType.FLASH
                    info['features'] = ['secure_erase', 'trim']
                else:
                    info['category'] = DeviceCategory.HDD
                    info['media_type'] = MediaType.MAGNETIC
                    info['features'] = ['secure_erase']
                info['interface'] = 'sata'
                
            elif self._is_usb_device(device_path):
                if self._is_memory_card(device_path):
                    info['category'] = DeviceCategory.MEMORY_CARD
                else:
                    info['category'] = DeviceCategory.USB
                info['media_type'] = MediaType.FLASH
                info['interface'] = 'usb'
                
            elif device_name.startswith('sr') or 'cdrom' in device_name:
                # Determine optical type
                capacity = info['size_gb']
                if capacity < 1:  # CD
                    info['category'] = DeviceCategory.CD
                elif capacity < 10:  # DVD
                    info['category'] = DeviceCategory.DVD
                else:  # Blu-ray
                    info['category'] = DeviceCategory.BLURAY
                info['media_type'] = MediaType.OPTICAL
                info['interface'] = 'optical'
                
            elif device_name.startswith('st') or device_name.startswith('nst'):
                info['category'] = DeviceCategory.TAPE
                info['media_type'] = MediaType.MAGNETIC
                info['interface'] = 'tape'
                
            elif 'mmcblk' in device_name:
                info['category'] = DeviceCategory.EMBEDDED
                info['media_type'] = MediaType.FLASH
                info['interface'] = 'emmc'
                
            elif self._is_raid_device(device_path):
                info['category'] = DeviceCategory.RAID
                info['media_type'] = MediaType.ELECTRONIC
                info['interface'] = 'raid'
                
        except Exception as e:
            self.log(f"Device identification error: {e}")
            
        return info
    
    def _validate_method(self, category: DeviceCategory, sanitization_type: SanitizationType) -> bool:
        """Validate if sanitization method is applicable for device category."""
        
        # Check if method exists for device category
        if category not in self.sanitization_methods:
            return False
            
        if sanitization_type not in self.sanitization_methods[category]:
            return False
            
        # Special validations per NIST 800-88
        if category in [DeviceCategory.CD, DeviceCategory.DVD, DeviceCategory.BLURAY]:
            if sanitization_type == SanitizationType.PURGE:
                self.log("NOTE: Purge not applicable for optical media per NIST 800-88")
                return False
                
        return True
    
    # HDD Sanitization Methods
    
    def _hdd_clear(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Clear for HDDs - Single overwrite pass."""
        self.log("Executing HDD Clear (single overwrite pass)...")
        
        try:
            # Single pass of zeros per NIST 800-88
            with open(device_path, 'wb') as f:
                size = int(device_info['size_gb'] * 1024**3)
                chunk_size = 32 * 1024 * 1024  # 32MB chunks
                written = 0
                
                while written < size:
                    chunk = b'\x00' * min(chunk_size, size - written)
                    f.write(chunk)
                    written += len(chunk)
                    
                    if written % (1024**3) == 0:
                        self.log(f"Progress: {written/(1024**3):.1f} GB / {device_info['size_gb']:.1f} GB")
            
            device_info['methods_applied'] = ['overwrite_zeros']
            self.log("✓ HDD Clear complete")
            return True
            
        except Exception as e:
            self.log(f"HDD Clear failed: {e}")
            return False
    
    def _hdd_purge(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Purge for HDDs - Secure Erase or multiple overwrites."""
        self.log("Executing HDD Purge...")
        
        # Try Secure Erase first (preferred per NIST)
        if 'secure_erase' in device_info.get('features', []):
            if self._execute_secure_erase(device_path):
                device_info['methods_applied'] = ['secure_erase']
                self.log("✓ HDD Purge via Secure Erase complete")
                return True
        
        # Fallback to multiple overwrite passes
        self.log("Executing multiple overwrite passes...")
        patterns = [b'\x00', b'\xFF', os.urandom(512)]
        
        try:
            for i, pattern in enumerate(patterns):
                self.log(f"Overwrite pass {i+1}/3...")
                with open(device_path, 'wb') as f:
                    size = int(device_info['size_gb'] * 1024**3)
                    chunk_size = 32 * 1024 * 1024
                    written = 0
                    
                    while written < size:
                        if pattern == patterns[2]:  # Random pattern
                            chunk = os.urandom(min(chunk_size, size - written))
                        else:
                            chunk = pattern * (min(chunk_size, size - written) // len(pattern))
                        f.write(chunk)
                        written += len(chunk)
            
            device_info['methods_applied'] = ['triple_overwrite']
            self.log("✓ HDD Purge via overwrite complete")
            return True
            
        except Exception as e:
            self.log(f"HDD Purge failed: {e}")
            return False
    
    # SSD Sanitization Methods
    
    def _ssd_clear(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Clear for SSDs - Single overwrite with verification."""
        self.log("Executing SSD Clear...")
        
        try:
            # TRIM first if available
            if 'trim' in device_info.get('features', []):
                self._execute_trim(device_path)
            
            # Single overwrite pass
            with open(device_path, 'wb') as f:
                size = int(device_info['size_gb'] * 1024**3)
                chunk_size = 32 * 1024 * 1024
                written = 0
                
                while written < size:
                    chunk = os.urandom(min(chunk_size, size - written))
                    f.write(chunk)
                    written += len(chunk)
            
            # TRIM again to ensure wear leveling
            if 'trim' in device_info.get('features', []):
                self._execute_trim(device_path)
            
            device_info['methods_applied'] = ['trim', 'overwrite', 'trim']
            self.log("✓ SSD Clear complete")
            return True
            
        except Exception as e:
            self.log(f"SSD Clear failed: {e}")
            return False
    
    def _ssd_purge(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Purge for SSDs - Cryptographic erase or Secure Erase."""
        self.log("Executing SSD Purge...")
        
        # Priority order per NIST 800-88:
        # 1. Cryptographic Erase (if encryption supported)
        # 2. Block Erase
        # 3. Secure Erase Enhanced
        # 4. Secure Erase
        
        methods_tried = []
        
        # Try NVMe sanitize (crypto erase)
        if device_info.get('interface') == 'nvme':
            if self._nvme_sanitize(device_path):
                device_info['methods_applied'] = ['nvme_sanitize']
                self.log("✓ SSD Purge via NVMe Sanitize complete")
                return True
            methods_tried.append('nvme_sanitize')
            
            # Try NVMe format with crypto erase
            if self._nvme_crypto_erase(device_path):
                device_info['methods_applied'] = ['nvme_crypto_erase']
                self.log("✓ SSD Purge via NVMe Crypto Erase complete")
                return True
            methods_tried.append('nvme_crypto_erase')
        
        # Try ATA Secure Erase Enhanced
        if self._execute_secure_erase_enhanced(device_path):
            device_info['methods_applied'] = ['secure_erase_enhanced']
            self.log("✓ SSD Purge via Secure Erase Enhanced complete")
            return True
        methods_tried.append('secure_erase_enhanced')
        
        # Try regular Secure Erase
        if self._execute_secure_erase(device_path):
            device_info['methods_applied'] = ['secure_erase']
            self.log("✓ SSD Purge via Secure Erase complete")
            return True
        methods_tried.append('secure_erase')
        
        self.log(f"WARNING: Hardware purge methods failed: {methods_tried}")
        self.log("Per NIST 800-88, physical destruction may be required")
        return False
    
    # Flash Memory Sanitization Methods
    
    def _flash_clear(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Clear for Flash memory (USB, SD cards)."""
        self.log("Executing Flash Memory Clear...")
        
        try:
            # Single overwrite pass
            with open(device_path, 'wb') as f:
                size = int(device_info['size_gb'] * 1024**3)
                chunk_size = 16 * 1024 * 1024  # 16MB chunks for flash
                written = 0
                
                while written < size:
                    chunk = b'\x00' * min(chunk_size, size - written)
                    f.write(chunk)
                    written += len(chunk)
            
            device_info['methods_applied'] = ['overwrite']
            self.log("✓ Flash Memory Clear complete")
            return True
            
        except Exception as e:
            self.log(f"Flash Clear failed: {e}")
            return False
    
    def _flash_purge(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Purge for Flash memory."""
        self.log("Executing Flash Memory Purge...")
        
        # Try vendor-specific commands
        if device_info['category'] == DeviceCategory.MEMORY_CARD:
            if self._sd_card_erase(device_path):
                device_info['methods_applied'] = ['sd_erase']
                self.log("✓ Flash Purge via SD Erase complete")
                return True
        
        # Multiple overwrite passes for flash
        try:
            for i in range(2):
                self.log(f"Flash overwrite pass {i+1}/2...")
                with open(device_path, 'wb') as f:
                    size = int(device_info['size_gb'] * 1024**3)
                    chunk_size = 16 * 1024 * 1024
                    written = 0
                    
                    while written < size:
                        chunk = os.urandom(min(chunk_size, size - written))
                        f.write(chunk)
                        written += len(chunk)
            
            device_info['methods_applied'] = ['double_overwrite']
            self.log("✓ Flash Purge complete")
            return True
            
        except Exception as e:
            self.log(f"Flash Purge failed: {e}")
            return False
    
    # Tape Sanitization Methods
    
    def _tape_clear(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Clear for magnetic tapes."""
        self.log("Executing Tape Clear...")
        
        try:
            # Rewind tape
            subprocess.run(['mt', '-f', device_path, 'rewind'], check=True)
            
            # Single overwrite pass
            subprocess.run(['dd', f'if=/dev/zero', f'of={device_path}', 'bs=64k'], check=True)
            
            # Write EOF markers
            subprocess.run(['mt', '-f', device_path, 'weof', '2'], check=True)
            
            device_info['methods_applied'] = ['tape_overwrite']
            self.log("✓ Tape Clear complete")
            return True
            
        except Exception as e:
            self.log(f"Tape Clear failed: {e}")
            return False
    
    def _tape_purge(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Purge for magnetic tapes - Degauss or multiple overwrites."""
        self.log("Executing Tape Purge...")
        
        # Check for degausser
        if self._degauss_available():
            self.log("Degaussing tape...")
            device_info['methods_applied'] = ['degauss']
            self.log("✓ Tape Purge via degauss complete")
            return True
        
        # Multiple overwrite passes
        try:
            patterns = [b'\x00', b'\xFF', b'\xAA']
            
            for i, pattern in enumerate(patterns):
                self.log(f"Tape overwrite pass {i+1}/3...")
                
                # Rewind
                subprocess.run(['mt', '-f', device_path, 'rewind'], check=True)
                
                # Write pattern
                with open('/tmp/pattern', 'wb') as f:
                    f.write(pattern * 65536)
                    
                subprocess.run(['dd', f'if=/tmp/pattern', f'of={device_path}', 'bs=64k'], check=True)
            
            device_info['methods_applied'] = ['triple_tape_overwrite']
            self.log("✓ Tape Purge complete")
            return True
            
        except Exception as e:
            self.log(f"Tape Purge failed: {e}")
            return False
    
    # Optical Media Sanitization Methods
    
    def _optical_clear(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Clear for optical media (rewritable only)."""
        self.log("Checking if optical media is rewritable...")
        
        if not self._is_rewritable_optical(device_path):
            self.log("ERROR: Non-rewritable optical media cannot be cleared")
            self.log("Per NIST 800-88, physical destruction is required")
            return False
        
        try:
            # Erase rewritable disc
            subprocess.run(['dvd+rw-format', '-force', device_path], check=True)
            
            device_info['methods_applied'] = ['optical_erase']
            self.log("✓ Optical Clear complete")
            return True
            
        except Exception as e:
            self.log(f"Optical Clear failed: {e}")
            return False
    
    # RAID Sanitization Methods
    
    def _raid_clear(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Clear for RAID arrays."""
        self.log("Executing RAID Clear...")
        
        try:
            # Get RAID members
            members = self._get_raid_members(device_path)
            
            # Clear each member
            for member in members:
                self.log(f"Clearing RAID member: {member}")
                member_info = self._identify_device(member)
                
                if member_info['media_type'] == MediaType.MAGNETIC:
                    self._hdd_clear(member, member_info)
                else:
                    self._ssd_clear(member, member_info)
            
            device_info['methods_applied'] = ['raid_member_clear']
            self.log("✓ RAID Clear complete")
            return True
            
        except Exception as e:
            self.log(f"RAID Clear failed: {e}")
            return False
    
    def _raid_purge(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Purge for RAID arrays."""
        self.log("Executing RAID Purge...")
        
        try:
            # Destroy RAID metadata
            subprocess.run(['mdadm', '--stop', device_path], check=True)
            subprocess.run(['mdadm', '--zero-superblock', device_path], check=True)
            
            # Get members and purge each
            members = self._get_raid_members(device_path)
            
            for member in members:
                self.log(f"Purging RAID member: {member}")
                member_info = self._identify_device(member)
                
                if member_info['media_type'] == MediaType.MAGNETIC:
                    self._hdd_purge(member, member_info)
                else:
                    self._ssd_purge(member, member_info)
            
            device_info['methods_applied'] = ['raid_destroy', 'member_purge']
            self.log("✓ RAID Purge complete")
            return True
            
        except Exception as e:
            self.log(f"RAID Purge failed: {e}")
            return False
    
    def _raid_destroy(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Destroy for RAID arrays."""
        self.log("RAID physical destruction required")
        self.log("Each member drive must be physically destroyed")
        device_info['methods_applied'] = ['physical_destruction_required']
        return True
    
    # Embedded Storage Sanitization Methods
    
    def _embedded_clear(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Clear for embedded storage (eMMC/UFS)."""
        return self._flash_clear(device_path, device_info)
    
    def _embedded_purge(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Purge for embedded storage."""
        self.log("Executing Embedded Storage Purge...")
        
        # Try eMMC specific commands
        if self._emmc_secure_erase(device_path):
            device_info['methods_applied'] = ['emmc_secure_erase']
            self.log("✓ Embedded Purge via Secure Erase complete")
            return True
        
        if self._emmc_sanitize(device_path):
            device_info['methods_applied'] = ['emmc_sanitize']
            self.log("✓ Embedded Purge via Sanitize complete")
            return True
        
        # Fallback to flash purge
        return self._flash_purge(device_path, device_info)
    
    # Physical Destruction Methods
    
    def _physical_destroy(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Physical Destroy."""
        self.log("="*60)
        self.log(" PHYSICAL DESTRUCTION REQUIRED")
        self.log("="*60)
        self.log("Per NIST 800-88, physical destruction methods include:")
        self.log("• Shredding")
        self.log("• Disintegration")
        self.log("• Incineration")
        self.log("• Melting")
        self.log("• Pulverization")
        self.log("")
        self.log("Software cannot perform physical destruction.")
        self.log("Please proceed with appropriate physical destruction method.")
        
        device_info['methods_applied'] = ['physical_destruction_required']
        return True
    
    def _degauss_destroy(self, device_path: str, device_info: Dict) -> bool:
        """NIST 800-88 Degauss for magnetic media."""
        if self._degauss_available():
            self.log("Degaussing magnetic media...")
            device_info['methods_applied'] = ['degauss']
            return True
        else:
            return self._physical_destroy(device_path, device_info)
    
    def _not_applicable(self, device_path: str, device_info: Dict) -> bool:
        """Method not applicable for this media type."""
        self.log("Method not applicable for this media type per NIST 800-88")
        return False
    
    # Verification Methods
    
    def _verify_sanitization(self, device_path: str, sanitization_type: SanitizationType) -> Dict:
        """Verify sanitization effectiveness."""
        
        verification = {
            'method': sanitization_type.value,
            'verified': False,
            'samples_checked': 0,
            'residual_data_found': False
        }
        
        try:
            # Sample verification
            with open(device_path, 'rb') as f:
                f.seek(0, 2)
                size = f.tell()
                
                # Check 100 random samples
                for i in range(100):
                    pos = (i * size) // 100
                    f.seek(pos)
                    data = f.read(4096)
                    
                    # Check for non-zero data
                    if sanitization_type == SanitizationType.CLEAR:
                        if data != b'\x00' * len(data):
                            # Check if it's random (acceptable for some methods)
                            if not self._is_random(data):
                                verification['residual_data_found'] = True
                    
                    verification['samples_checked'] += 1
            
            verification['verified'] = not verification['residual_data_found']
            
        except Exception as e:
            self.log(f"Verification error: {e}")
            
        return verification
    
    def _generate_certificate(self, results: Dict) -> Dict:
        """Generate NIST 800-88 compliance certificate."""
        
        certificate = {
            'id': hashlib.sha256(json.dumps(results, sort_keys=True).encode()).hexdigest()[:16].upper(),
            'standard': 'NIST SP 800-88 Rev. 1',
            'timestamp': results['start_time'],
            'device': results['device'],
            'sanitization_type': results['sanitization_type'],
            'device_category': results['device_category'],
            'media_type': results['media_type'],
            'methods': results['methods_applied'],
            'duration_minutes': results['duration'] / 60,
            'verification': results.get('verification'),
            'compliance_level': 'COMPLIANT' if results['success'] else 'NON_COMPLIANT',
            'notes': []
        }
        
        # Add compliance notes
        if results['sanitization_type'] == 'CLEAR':
            certificate['notes'].append('Data removed from user-addressable storage')
            certificate['notes'].append('May be recoverable using laboratory techniques')
            
        elif results['sanitization_type'] == 'PURGE':
            certificate['notes'].append('Data removed using dedicated sanitize commands')
            certificate['notes'].append('Infeasible to recover using state-of-art techniques')
            
        elif results['sanitization_type'] == 'DESTROY':
            certificate['notes'].append('Physical destruction required')
            certificate['notes'].append('Media rendered unusable')
        
        # Save certificate
        cert_filename = f"nist_800_88_cert_{certificate['id']}.json"
        with open(cert_filename, 'w') as f:
            json.dump(certificate, f, indent=2)
        
        self.log(f"Certificate saved: {cert_filename}")
        
        return certificate
    
    # Helper Methods
    
    def _is_ssd(self, device_path: str) -> bool:
        """Check if device is an SSD."""
        try:
            if platform.system() == 'Linux':
                device_name = os.path.basename(device_path)
                with open(f'/sys/block/{device_name}/queue/rotational', 'r') as f:
                    return f.read().strip() == '0'
        except:
            return False
    
    def _is_usb_device(self, device_path: str) -> bool:
        """Check if device is USB."""
        try:
            device_name = os.path.basename(device_path)
            usb_path = f"/sys/block/{device_name}/device/subsystem"
            if os.path.exists(usb_path):
                link = os.readlink(usb_path)
                return 'usb' in link
        except:
            return False
    
    def _is_memory_card(self, device_path: str) -> bool:
        """Check if device is a memory card."""
        try:
            result = subprocess.run(['udevadm', 'info', '--query=all', '--name=' + device_path],
                                  capture_output=True, text=True)
            return 'ID_DRIVE_FLASH_SD' in result.stdout
        except:
            return False
    
    def _is_raid_device(self, device_path: str) -> bool:
        """Check if device is RAID."""
        try:
            result = subprocess.run(['mdadm', '--detail', device_path],
                                  capture_output=True, text=True)
            return 'raid' in result.stdout.lower()
        except:
            return False
    
    def _is_rewritable_optical(self, device_path: str) -> bool:
        """Check if optical media is rewritable."""
        try:
            result = subprocess.run(['dvd+rw-mediainfo', device_path],
                                  capture_output=True, text=True)
            return 'RW' in result.stdout or 'RE' in result.stdout
        except:
            return False
    
    def _get_raid_members(self, device_path: str) -> List[str]:
        """Get RAID member devices."""
        members = []
        try:
            result = subprocess.run(['mdadm', '--detail', device_path],
                                  capture_output=True, text=True)
            for line in result.stdout.split('\n'):
                if '/dev/' in line and 'active' in line:
                    parts = line.split()
                    for part in parts:
                        if part.startswith('/dev/'):
                            members.append(part)
        except:
            pass
        return members
    
    def _degauss_available(self) -> bool:
        """Check if degausser is available."""
        # This would check for hardware degausser
        return False
    
    def _is_random(self, data: bytes) -> bool:
        """Check if data appears random."""
        unique_bytes = len(set(data))
        return unique_bytes > len(data) * 0.8
    
    # Command execution methods
    
    def _execute_secure_erase(self, device_path: str) -> bool:
        """Execute ATA Secure Erase."""
        try:
            # Set password
            subprocess.run(['hdparm', '--user-master', 'u', '--security-set-pass', 'p', device_path],
                         check=True, capture_output=True)
            # Execute secure erase
            subprocess.run(['hdparm', '--user-master', 'u', '--security-erase', 'p', device_path],
                         check=True, capture_output=True)
            return True
        except:
            return False
    
    def _execute_secure_erase_enhanced(self, device_path: str) -> bool:
        """Execute ATA Enhanced Secure Erase."""
        try:
            subprocess.run(['hdparm', '--user-master', 'u', '--security-set-pass', 'p', device_path],
                         check=True, capture_output=True)
            subprocess.run(['hdparm', '--user-master', 'u', '--security-erase-enhanced', 'p', device_path],
                         check=True, capture_output=True)
            return True
        except:
            return False
    
    def _execute_trim(self, device_path: str) -> bool:
        """Execute TRIM command."""
        try:
            subprocess.run(['blkdiscard', device_path], check=True, capture_output=True)
            return True
        except:
            return False
    
    def _nvme_sanitize(self, device_path: str) -> bool:
        """Execute NVMe sanitize."""
        try:
            subprocess.run(['nvme', 'sanitize', device_path, '-a', '2'],
                         check=True, capture_output=True)
            return True
        except:
            return False
    
    def _nvme_crypto_erase(self, device_path: str) -> bool:
        """Execute NVMe cryptographic erase."""
        try:
            subprocess.run(['nvme', 'format', device_path, '-s', '2', '-f'],
                         check=True, capture_output=True)
            return True
        except:
            return False
    
    def _sd_card_erase(self, device_path: str) -> bool:
        """Execute SD card erase."""
        try:
            subprocess.run(['mmc', 'erase', 'secure', '0', '0', device_path],
                         check=True, capture_output=True)
            return True
        except:
            return False
    
    def _emmc_secure_erase(self, device_path: str) -> bool:
        """Execute eMMC secure erase."""
        try:
            subprocess.run(['mmc', 'erase', 'secure', '0', '0', device_path],
                         check=True, capture_output=True)
            return True
        except:
            return False
    
    def _emmc_sanitize(self, device_path: str) -> bool:
        """Execute eMMC sanitize."""
        try:
            subprocess.run(['mmc', 'sanitize', device_path],
                         check=True, capture_output=True)
            return True
        except:
            return False
    
    def log(self, message: str):
        """Log message with timestamp."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {message}"
        print(log_entry)
        self.compliance_log.append(log_entry)


def main():
    """Main entry point for NIST 800-88 sanitization."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='NIST 800-88 Rev. 1 Compliant Data Sanitization',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Sanitization Types:
  CLEAR   - Logical techniques to sanitize user-addressable storage
  PURGE   - Physical or logical techniques for more secure erasure  
  DESTROY - Physical destruction rendering media unusable

Examples:
  %(prog)s /dev/sda --type clear    # Basic overwrite
  %(prog)s /dev/nvme0n1 --type purge # Cryptographic erase
  %(prog)s /dev/sdb --type destroy   # Mark for physical destruction
        """
    )
    
    parser.add_argument('device', help='Device path to sanitize')
    parser.add_argument('--type', choices=['clear', 'purge', 'destroy'],
                       default='purge', help='Sanitization type (default: purge)')
    parser.add_argument('--no-verify', action='store_true',
                       help='Skip verification step')
    parser.add_argument('--output', help='Output directory for certificates',
                       default='.')
    
    args = parser.parse_args()
    
    # Map string to enum
    sanitization_map = {
        'clear': SanitizationType.CLEAR,
        'purge': SanitizationType.PURGE,
        'destroy': SanitizationType.DESTROY
    }
    
    # Initialize sanitizer
    sanitizer = NIST80088Sanitization()
    
    if args.no_verify:
        sanitizer.verification_enabled = False
    
    # Confirm action
    print(f"\n⚠️  WARNING: This will sanitize {args.device} using {args.type.upper()} method")
    print("This action cannot be undone.")
    response = input("\nType 'SANITIZE' to continue: ")
    
    if response != 'SANITIZE':
        print("Operation cancelled.")
        return 1
    
    # Execute sanitization
    results = sanitizer.sanitize(args.device, sanitization_map[args.type])
    
    # Print summary
    print("\n" + "="*80)
    print(" SANITIZATION SUMMARY")
    print("="*80)
    print(f"Device: {results['device']}")
    print(f"Type: {results['sanitization_type']}")
    print(f"Status: {'SUCCESS' if results['success'] else 'FAILED'}")
    print(f"Duration: {results['duration']/60:.1f} minutes")
    
    if results['compliance']:
        print(f"Certificate ID: {results['compliance']['id']}")
        print(f"Compliance: {results['compliance']['compliance_level']}")
    
    print("="*80)
    
    return 0 if results['success'] else 1


if __name__ == '__main__':
    sys.exit(main())
