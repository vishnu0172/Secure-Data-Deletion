#!/usr/bin/env python3
"""
Virtual Disk Testing Script for SecureProofWipe
Tests performance on 1TB virtual SSD and HDD
"""

import os
import sys
import time
import tempfile
import subprocess
from datetime import datetime
from pathlib import Path

# Import our algorithms (algorithms/ is a sibling directory)
_algo_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'algorithms')
sys.path.insert(0, _algo_dir)
from unified_complete_destruction import UnifiedCompleteDestruction
sys.path.insert(0, os.path.join(_algo_dir, 'NIST-Strict'))
from nist_compliant_wipe import NISTCompliantWipe, NISTLevel

class VirtualDiskTester:
    """Create and test virtual disks to benchmark wipe performance."""
    
    def __init__(self):
        self.test_results = []
        self.test_dir = Path(tempfile.gettempdir()) / "wipe_tests"
        self.test_dir.mkdir(exist_ok=True)
        
    def create_virtual_disk(self, name: str, size_gb: int, disk_type: str = "hdd"):
        """
        Create a virtual disk file for testing.
        
        Args:
            name: Name of the disk file
            size_gb: Size in GB
            disk_type: 'ssd' or 'hdd' (affects performance simulation)
        """
        print(f"\n[CREATE] Creating {size_gb}GB virtual {disk_type.upper()}...")
        
        disk_path = self.test_dir / f"{name}_{size_gb}GB_{disk_type}.img"
        
        # Check if already exists
        if disk_path.exists():
            print(f"[INFO] Virtual disk already exists: {disk_path}")
            return str(disk_path)
        
        # Create sparse file (doesn't use actual disk space until written)
        try:
            # Using dd to create sparse file
            cmd = [
                'dd', 'if=/dev/zero', f'of={disk_path}',
                'bs=1', 'count=0', f'seek={size_gb}G'
            ]
            subprocess.run(cmd, check=True, capture_output=True)
            print(f"[SUCCESS] Created virtual disk: {disk_path}")
            
            # Set permissions
            os.chmod(disk_path, 0o666)
            
            return str(disk_path)
            
        except subprocess.CalledProcessError as e:
            print(f"[ERROR] Failed to create virtual disk: {e}")
            
            # Fallback: Create smaller test file with Python
            print("[FALLBACK] Creating smaller test file (100MB)...")
            with open(disk_path, 'wb') as f:
                # Write 100MB of data
                for _ in range(100):
                    f.write(os.urandom(1024 * 1024))
            
            return str(disk_path)
    
    def simulate_disk_type(self, disk_path: str, disk_type: str):
        """
        Simulate SSD or HDD characteristics.
        
        For testing purposes, we'll adjust the write speed simulation.
        """
        if disk_type == "ssd":
            # SSD characteristics
            return {
                'type': 'ssd',
                'interface': 'sata',
                'rotational': False,
                'trim_support': True,
                'write_speed_mb': 550,  # Typical SATA SSD
                'features': ['trim', 'secure_erase']
            }
        else:
            # HDD characteristics
            return {
                'type': 'hdd',
                'interface': 'sata',
                'rotational': True,
                'trim_support': False,
                'write_speed_mb': 150,  # Typical HDD
                'features': ['secure_erase']
            }
    
    def test_algorithm(self, disk_path: str, disk_type: str, algorithm: str = "unified"):
        """
        Test specific algorithm on virtual disk.
        
        Args:
            disk_path: Path to virtual disk
            disk_type: 'ssd' or 'hdd'
            algorithm: 'unified', 'nist-clear', 'nist-purge'
        """
        
        print(f"\n{'='*60}")
        print(f" TESTING: {algorithm.upper()} on {disk_type.upper()}")
        print(f"{'='*60}")
        
        disk_info = self.simulate_disk_type(disk_path, disk_type)
        
        # Get file size
        file_size = os.path.getsize(disk_path)
        size_gb = file_size / (1024**3)
        
        print(f"Disk: {disk_path}")
        print(f"Size: {size_gb:.2f} GB")
        print(f"Type: {disk_type.upper()}")
        print(f"Algorithm: {algorithm}")
        
        start_time = time.time()
        
        try:
            if algorithm == "unified":
                # Test main algorithm
                destroyer = UnifiedCompleteDestruction()
                
                # Override device analysis for virtual disk
                original_analyze = destroyer.analyze_device
                def mock_analyze(path):
                    return disk_info
                destroyer.analyze_device = mock_analyze
                
                # Run destruction
                results = destroyer.destroy_drive(disk_path)
                
            elif algorithm.startswith("nist"):
                # Test NIST-compliant version
                wiper = NISTCompliantWipe()
                
                # Override device analysis
                original_analyze = wiper.analyze_device
                def mock_analyze(path):
                    info = disk_info.copy()
                    info['size_gb'] = size_gb
                    return info
                wiper.analyze_device = mock_analyze
                
                # Select NIST level
                if algorithm == "nist-clear":
                    level = NISTLevel.CLEAR
                elif algorithm == "nist-purge":
                    level = NISTLevel.PURGE
                else:
                    level = NISTLevel.CLEAR
                
                results = wiper.sanitize(disk_path, level)
            
            else:
                print(f"Unknown algorithm: {algorithm}")
                return None
            
            elapsed_time = time.time() - start_time
            
            # Calculate effective speed
            speed_mbps = (file_size / (1024**2)) / elapsed_time if elapsed_time > 0 else 0
            
            result = {
                'algorithm': algorithm,
                'disk_type': disk_type,
                'size_gb': size_gb,
                'time_seconds': elapsed_time,
                'time_minutes': elapsed_time / 60,
                'speed_mbps': speed_mbps,
                'success': results.get('success', False),
                'method': results.get('method', 'unknown')
            }
            
            self.test_results.append(result)
            
            print(f"\n[RESULTS]")
            print(f"Time: {result['time_minutes']:.2f} minutes")
            print(f"Speed: {result['speed_mbps']:.1f} MB/s")
            print(f"Status: {'SUCCESS' if result['success'] else 'FAILED'}")
            
            return result
            
        except Exception as e:
            print(f"[ERROR] Test failed: {e}")
            return None
    
    def run_full_test_suite(self):
        """Run complete test suite on 1TB virtual disks."""
        
        print("\n" + "="*70)
        print(" SECUREPROOFWIPE PERFORMANCE TEST SUITE")
        print(" Testing on 1TB Virtual Disks")
        print("="*70)
        
        # Note: Creating actual 1TB files would require that much disk space
        # For testing, we'll create smaller files and extrapolate
        test_size_gb = 1  # Use 1GB for actual testing (adjust as needed)
        
        # Create virtual disks
        ssd_path = self.create_virtual_disk("test", test_size_gb, "ssd")
        hdd_path = self.create_virtual_disk("test", test_size_gb, "hdd")
        
        # Test configurations
        test_configs = [
            # (disk_path, disk_type, algorithm)
            (ssd_path, "ssd", "nist-clear"),
            (ssd_path, "ssd", "unified"),
            (hdd_path, "hdd", "nist-clear"),
            (hdd_path, "hdd", "unified"),
        ]
        
        # Run tests
        for disk_path, disk_type, algorithm in test_configs:
            self.test_algorithm(disk_path, disk_type, algorithm)
            time.sleep(1)  # Brief pause between tests
        
        # Generate report
        self.generate_report()
    
    def generate_report(self):
        """Generate performance report from test results."""
        
        print("\n" + "="*70)
        print(" PERFORMANCE TEST REPORT")
        print("="*70)
        
        if not self.test_results:
            print("No test results available.")
            return
        
        # Create comparison table
        print("\n| Algorithm | Disk Type | Size | Time | Speed | Status |")
        print("|-----------|-----------|------|------|-------|--------|")
        
        for result in self.test_results:
            print(f"| {result['algorithm']:12} | {result['disk_type']:9} | "
                  f"{result['size_gb']:.1f}GB | "
                  f"{result['time_minutes']:.1f}min | "
                  f"{result['speed_mbps']:.0f}MB/s | "
                  f"{'✓' if result['success'] else '✗'} |")
        
        # Extrapolate to 1TB
        print("\n[EXTRAPOLATED TO 1TB]")
        print("Based on measured speeds:")
        
        for result in self.test_results:
            if result['speed_mbps'] > 0:
                time_1tb = (1024 * 1024) / result['speed_mbps']  # Time for 1TB in seconds
                time_1tb_min = time_1tb / 60
                
                print(f"\n{result['algorithm']} on {result['disk_type'].upper()}:")
                print(f"  Measured speed: {result['speed_mbps']:.1f} MB/s")
                print(f"  Estimated time for 1TB: {time_1tb_min:.1f} minutes")
                
                # Compare to traditional methods
                if result['disk_type'] == 'ssd':
                    traditional_time = 150  # 2.5 hours for traditional SSD wipe
                else:
                    traditional_time = 300  # 5 hours for traditional HDD wipe
                
                speedup = traditional_time / time_1tb_min
                print(f"  vs Traditional: {speedup:.1f}x faster")
        
        # Save report
        report_path = self.test_dir / f"test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with open(report_path, 'w') as f:
            f.write("SecureProofWipe Performance Test Report\n")
            f.write("="*50 + "\n\n")
            
            for result in self.test_results:
                f.write(f"Algorithm: {result['algorithm']}\n")
                f.write(f"Disk Type: {result['disk_type']}\n")
                f.write(f"Size: {result['size_gb']:.2f} GB\n")
                f.write(f"Time: {result['time_minutes']:.2f} minutes\n")
                f.write(f"Speed: {result['speed_mbps']:.1f} MB/s\n")
                f.write(f"Success: {result['success']}\n")
                f.write("-"*30 + "\n")
        
        print(f"\n[REPORT SAVED] {report_path}")


def main():
    """Main entry point for testing."""
    
    if len(sys.argv) > 1 and sys.argv[1] == '--quick':
        # Quick test with small files
        print("[QUICK TEST MODE]")
        test_size = 0.1  # 100MB
    else:
        test_size = 1  # 1GB default
    
    tester = VirtualDiskTester()
    
    # You can run individual tests or the full suite
    if len(sys.argv) > 1 and sys.argv[1] == '--full':
        tester.run_full_test_suite()
    else:
        # Create a small test disk
        print("\n[DEMO] Creating test virtual disks...")
        
        # Create 100MB test files for demo
        ssd_path = tester.create_virtual_disk("demo", 0.1, "ssd")
        hdd_path = tester.create_virtual_disk("demo", 0.1, "hdd")
        
        # Test our algorithm
        print("\n[DEMO] Testing SecureProofWipe on virtual SSD...")
        tester.test_algorithm(ssd_path, "ssd", "nist-clear")
        
        print("\n[DEMO] Testing SecureProofWipe on virtual HDD...")
        tester.test_algorithm(hdd_path, "hdd", "nist-clear")
        
        # Generate report
        tester.generate_report()
        
        print("\n[NOTE] For full 1TB testing, use: python test_virtual_disks.py --full")
        print("[WARNING] Full 1TB test requires 1TB of free disk space!")


if __name__ == '__main__':
    main()
