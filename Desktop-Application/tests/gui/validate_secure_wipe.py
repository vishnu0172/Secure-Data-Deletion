#!/usr/bin/env python3
"""
Data Recovery Validation Script for Secure Wipe Algorithm
This script validates the effectiveness of the secure wipe by:
1. Creating test data on USB drive
2. Testing recovery after normal format
3. Testing recovery after secure wipe
4. Comparing and documenting results
"""

import os
import sys
import time
import subprocess
import hashlib
from pathlib import Path
import json
from datetime import datetime

class SecureWipeValidator:
    def __init__(self, device_path, test_dir="/tmp/wipe_validation"):
        self.device_path = device_path
        self.test_dir = Path(test_dir)
        self.test_dir.mkdir(exist_ok=True)
        self.results = {
            "device": device_path,
            "timestamp": datetime.now().isoformat(),
            "tests": {}
        }
    
    def create_test_data(self):
        """Create test data files for recovery testing"""
        print("📁 Creating test data...")
        
        # Mount the device first
        mount_point = "/mnt/usb_test"
        os.makedirs(mount_point, exist_ok=True)
        
        try:
            # Format the device with a filesystem first
            subprocess.run(f"sudo mkfs.ext4 -F {self.device_path}", shell=True, check=True)
            time.sleep(1)
            
            # Mount the device
            subprocess.run(f"sudo mount {self.device_path} {mount_point}", shell=True, check=True)
            
            # Create test files
            test_files = []
            
            # Create a test image file (simulating photo)
            img_content = b"\\xFF\\xD8\\xFF\\xE0" + b"FAKE_JPEG_HEADER" + b"X" * 1024 * 100  # 100KB fake JPEG
            img_path = f"{mount_point}/test_photo.jpg"
            with open(img_path, "wb") as f:
                f.write(img_content)
            test_files.append(("test_photo.jpg", hashlib.md5(img_content).hexdigest()))
            
            # Create a text document
            txt_content = "This is a secret document that should not be recoverable after secure wipe.\\n" * 100
            txt_path = f"{mount_point}/secret_document.txt"
            with open(txt_path, "w") as f:
                f.write(txt_content)
            test_files.append(("secret_document.txt", hashlib.md5(txt_content.encode()).hexdigest()))
            
            # Create a PDF-like file
            pdf_content = b"%PDF-1.4\\nFAKE PDF CONTENT\\n" + b"Y" * 1024 * 50  # 50KB fake PDF
            pdf_path = f"{mount_point}/confidential.pdf"
            with open(pdf_path, "wb") as f:
                f.write(pdf_content)
            test_files.append(("confidential.pdf", hashlib.md5(pdf_content).hexdigest()))
            
            # Sync to ensure data is written
            subprocess.run("sync", shell=True)
            time.sleep(2)
            
            # Unmount
            subprocess.run(f"sudo umount {mount_point}", shell=True, check=True)
            
            self.results["test_files"] = test_files
            print(f"✅ Created {len(test_files)} test files")
            return test_files
            
        except Exception as e:
            print(f"❌ Error creating test data: {e}")
            try:
                subprocess.run(f"sudo umount {mount_point}", shell=True, check=False)
            except:
                pass
            raise
    
    def test_normal_format_recovery(self):
        """Test data recovery after normal format"""
        print("\\n🔄 Testing recovery after normal format...")
        
        # Perform normal format
        try:
            subprocess.run(f"sudo mkfs.ext4 -F {self.device_path}", shell=True, check=True)
            print("✅ Normal format completed")
        except Exception as e:
            print(f"❌ Normal format failed: {e}")
            return
        
        # Attempt data recovery
        recovery_results = self._attempt_recovery("normal_format")
        self.results["tests"]["normal_format"] = recovery_results
        
        print(f"📊 Normal format recovery: {recovery_results['files_recovered']} files recovered")
    
    def test_secure_wipe_recovery(self):
        """Test data recovery after secure wipe"""
        print("\\n🔒 Testing recovery after secure wipe...")
        
        # Import and use the secure wipe engine
        try:
            from secure_wipe_bridge_patched import SecureWipeEngineAsync
            
            def progress_callback(progress):
                if progress.percentage % 10 == 0:  # Print every 10%
                    print(f"  Progress: {progress.percentage:.1f}% - {progress.current_operation}")
            
            engine = SecureWipeEngineAsync()
            
            # Start secure wipe
            print("  Starting secure wipe...")
            engine.start_wipe(self.device_path, progress_callback)
            
            # Wait for completion
            while engine.is_wipe_in_progress():
                time.sleep(1)
            
            # Get result
            result = engine.get_wipe_result()
            
            if result.success:
                print("✅ Secure wipe completed successfully")
                self.results["secure_wipe_result"] = {
                    "success": True,
                    "time_taken": result.total_time_seconds,
                    "methods_used": [m.name for m in result.methods_used],
                    "certificate_id": result.certificate_id
                }
            else:
                print(f"❌ Secure wipe failed: {result.error_message}")
                self.results["secure_wipe_result"] = {
                    "success": False,
                    "error": result.error_message
                }
                return
                
        except Exception as e:
            print(f"❌ Secure wipe error: {e}")
            return
        
        # Attempt data recovery after secure wipe
        recovery_results = self._attempt_recovery("secure_wipe")
        self.results["tests"]["secure_wipe"] = recovery_results
        
        print(f"📊 Secure wipe recovery: {recovery_results['files_recovered']} files recovered")
    
    def _attempt_recovery(self, test_name):
        """Attempt to recover data using multiple tools"""
        recovery_dir = self.test_dir / f"recovery_{test_name}"
        recovery_dir.mkdir(exist_ok=True)
        
        results = {
            "test_name": test_name,
            "timestamp": datetime.now().isoformat(),
            "tools_used": [],
            "files_recovered": 0,
            "recovered_files": [],
            "tool_results": {}
        }
        
        # Create a disk image first (safer for testing)
        image_file = recovery_dir / "disk_image.dd"
        print(f"  Creating disk image: {image_file}")
        try:
            subprocess.run(f"sudo dd if={self.device_path} of={image_file} bs=1M count=100", 
                         shell=True, check=True, capture_output=True)
        except Exception as e:
            print(f"  ⚠️  Failed to create disk image: {e}")
            return results
        
        # Test with PhotoRec (from TestDisk package)
        print("  🔍 Testing with PhotoRec...")
        photorec_dir = recovery_dir / "photorec"
        photorec_dir.mkdir(exist_ok=True)
        
        try:
            # Run photorec in batch mode
            cmd = f"sudo photorec /log /d {photorec_dir} {image_file}"
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120)
            
            # Count recovered files
            recovered_files = list(photorec_dir.rglob("*"))
            recovered_files = [f for f in recovered_files if f.is_file()]
            
            tool_result = {
                "files_found": len(recovered_files),
                "file_types": [f.suffix for f in recovered_files],
                "success": result.returncode == 0
            }
            results["tool_results"]["photorec"] = tool_result
            results["files_recovered"] += len(recovered_files)
            results["tools_used"].append("photorec")
            
            print(f"    PhotoRec found: {len(recovered_files)} files")
            
        except Exception as e:
            print(f"    PhotoRec failed: {e}")
            results["tool_results"]["photorec"] = {"error": str(e), "success": False}
        
        # Test with Foremost
        print("  🔍 Testing with Foremost...")
        foremost_dir = recovery_dir / "foremost"
        foremost_dir.mkdir(exist_ok=True)
        
        try:
            cmd = f"sudo foremost -t all -i {image_file} -o {foremost_dir}"
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120)
            
            # Count recovered files
            recovered_files = list(foremost_dir.rglob("*"))
            recovered_files = [f for f in recovered_files if f.is_file() and not f.name.startswith("audit")]
            
            tool_result = {
                "files_found": len(recovered_files),
                "file_types": [f.suffix for f in recovered_files],
                "success": result.returncode == 0
            }
            results["tool_results"]["foremost"] = tool_result
            results["files_recovered"] += len(recovered_files)
            if "foremost" not in results["tools_used"]:
                results["tools_used"].append("foremost")
            
            print(f"    Foremost found: {len(recovered_files)} files")
            
        except Exception as e:
            print(f"    Foremost failed: {e}")
            results["tool_results"]["foremost"] = {"error": str(e), "success": False}
        
        # Analyze recovered files for original content
        results["content_analysis"] = self._analyze_recovered_content(recovery_dir)
        
        return results
    
    def _analyze_recovered_content(self, recovery_dir):
        """Analyze recovered files to see if original content is detectable"""
        analysis = {
            "total_files_analyzed": 0,
            "files_with_original_signatures": 0,
            "detected_patterns": []
        }
        
        original_hashes = [file_info[1] for file_info in self.results.get("test_files", [])]
        signature_patterns = [
            (b"\\xFF\\xD8\\xFF\\xE0", "JPEG header"),
            (b"%PDF", "PDF header"),
            (b"This is a secret document", "Secret text content"),
            (b"FAKE_JPEG_HEADER", "Test JPEG marker"),
            (b"FAKE PDF CONTENT", "Test PDF marker")
        ]
        
        for recovered_file in recovery_dir.rglob("*"):
            if not recovered_file.is_file() or recovered_file.stat().st_size == 0:
                continue
                
            analysis["total_files_analyzed"] += 1
            
            try:
                with open(recovered_file, "rb") as f:
                    content = f.read(1024)  # Read first 1KB
                    
                    # Check for original file signatures
                    for pattern, description in signature_patterns:
                        if pattern in content:
                            analysis["files_with_original_signatures"] += 1
                            analysis["detected_patterns"].append({
                                "file": str(recovered_file),
                                "pattern": description,
                                "size": recovered_file.stat().st_size
                            })
                            break
                            
            except Exception:
                continue
        
        return analysis
    
    def generate_report(self):
        """Generate a comprehensive validation report"""
        report_file = self.test_dir / "validation_report.json"
        
        # Calculate effectiveness metrics
        normal_recovered = self.results["tests"].get("normal_format", {}).get("files_recovered", 0)
        secure_recovered = self.results["tests"].get("secure_wipe", {}).get("files_recovered", 0)
        
        normal_patterns = len(self.results["tests"].get("normal_format", {}).get("content_analysis", {}).get("detected_patterns", []))
        secure_patterns = len(self.results["tests"].get("secure_wipe", {}).get("content_analysis", {}).get("detected_patterns", []))
        
        self.results["summary"] = {
            "normal_format_recovery": {
                "files_recovered": normal_recovered,
                "patterns_detected": normal_patterns
            },
            "secure_wipe_recovery": {
                "files_recovered": secure_recovered,
                "patterns_detected": secure_patterns
            },
            "effectiveness": {
                "file_recovery_reduction": max(0, normal_recovered - secure_recovered),
                "pattern_detection_reduction": max(0, normal_patterns - secure_patterns),
                "effectiveness_percentage": round((1 - (secure_recovered / max(1, normal_recovered))) * 100, 2) if normal_recovered > 0 else 100
            }
        }
        
        # Save detailed report
        with open(report_file, "w") as f:
            json.dump(self.results, f, indent=2)
        
        # Print summary
        print("\\n" + "="*60)
        print("🔍 SECURE WIPE VALIDATION REPORT")
        print("="*60)
        print(f"Device tested: {self.device_path}")
        print(f"Test files created: {len(self.results.get('test_files', []))}")
        print()
        print("📊 RECOVERY COMPARISON:")
        print(f"  Normal Format Recovery:")
        print(f"    Files recovered: {normal_recovered}")
        print(f"    Original patterns detected: {normal_patterns}")
        print()
        print(f"  Secure Wipe Recovery:")
        print(f"    Files recovered: {secure_recovered}")
        print(f"    Original patterns detected: {secure_patterns}")
        print()
        print("🎯 EFFECTIVENESS METRICS:")
        effectiveness = self.results["summary"]["effectiveness"]
        print(f"  File recovery reduction: {effectiveness['file_recovery_reduction']} files")
        print(f"  Pattern detection reduction: {effectiveness['pattern_detection_reduction']} patterns")
        print(f"  Overall effectiveness: {effectiveness['effectiveness_percentage']}%")
        print()
        print(f"📄 Detailed report saved to: {report_file}")
        print("="*60)
        
        return self.results

def main():
    if len(sys.argv) != 2:
        print("Usage: sudo python3 validate_secure_wipe.py /dev/sdX")
        print("WARNING: This will destroy all data on the specified device!")
        return 1
    
    device_path = sys.argv[1]
    
    # Safety check
    if not os.path.exists(device_path):
        print(f"❌ Device {device_path} does not exist")
        return 1
    
    # Confirm with user
    print(f"⚠️  WARNING: This will test data recovery on {device_path}")
    print("This will PERMANENTLY destroy any existing data on the device!")
    print("The test will:")
    print("1. Create test files on the device")
    print("2. Format the device normally and test recovery")
    print("3. Recreate test files")
    print("4. Perform secure wipe and test recovery")
    print("5. Generate a comparison report")
    print()
    response = input("Type 'YES' to continue: ")
    if response != 'YES':
        print("Test cancelled.")
        return 0
    
    print(f"\\n🚀 Starting secure wipe validation on {device_path}...")
    
    validator = SecureWipeValidator(device_path)
    
    try:
        # Phase 1: Test normal format recovery
        validator.create_test_data()
        validator.test_normal_format_recovery()
        
        # Phase 2: Test secure wipe recovery  
        validator.create_test_data()  # Recreate test data
        validator.test_secure_wipe_recovery()
        
        # Phase 3: Generate report
        validator.generate_report()
        
        print("\\n✅ Validation completed successfully!")
        
    except Exception as e:
        print(f"\\n❌ Validation failed: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    _is_admin = (os.geteuid() == 0) if hasattr(os, 'geteuid') else (os.name == 'nt' and __import__('ctypes').windll.shell32.IsUserAnAdmin() != 0)
    if not _is_admin:
        print("This script requires root privileges. Please run with sudo.")
        sys.exit(1)
    
    sys.exit(main())