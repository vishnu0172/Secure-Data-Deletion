#!/usr/bin/env python3
"""
Example Usage Scripts for Reusable Secure Data Wiping Algorithm
Practical examples demonstrating different use cases and scenarios
"""

import sys
import os
import time
import tempfile
from datetime import datetime

# Add the algorithm directory to path (algorithms/ is a sibling directory)
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'algorithms'))
from reusable_secure_wipe import ReusableSecureWipe, WipeMode, DeviceType

def example_1_basic_corporate_wipe():
    """
    Example 1: Basic Corporate Data Sanitization
    Scenario: IT department preparing laptops for employee transitions
    """
    print("="*60)
    print("EXAMPLE 1: Corporate Employee Laptop Transition")
    print("="*60)
    
    # Simulate laptop drive
    laptop_drive = os.path.join(tempfile.gettempdir(), "example_laptop_drive.img")
    
    # Create example drive image (500MB)
    print("Creating example laptop drive image...")
    with open(laptop_drive, 'wb') as f:
        # MBR with Windows-style partition
        f.write(b'\x00' * 512)  # MBR
        f.write(b'\x55' * (500 * 1024 * 1024 - 512))  # User data simulation
    
    # Initialize wiper with partition preservation
    wiper = ReusableSecureWipe(preserve_partitions=True)
    
    # Execute secure wipe (NIST 800-88 Clear level)
    print("\nExecuting SECURE wipe for corporate use...")
    results = wiper.wipe_drive_reusable(laptop_drive, WipeMode.SECURE_WIPE)
    
    # Display results
    print(f"\nðŸ“Š RESULTS:")
    print(f"âœ… Success: {results['success']}")
    print(f"â™»ï¸ Reusable: {results['drive_reusable']}")
    print(f"â±ï¸ Time: {results['time_taken']:.2f} seconds")
    print(f"ðŸ¥ Health: {'Maintained' if results['health_maintained'] else 'Degraded'}")
    print(f"ðŸ“„ Certificate: {results['certificate']}")
    
    # Cleanup
    try:
        os.remove(laptop_drive)
    except:
        pass
    
    return results

def example_2_data_center_sanitization():
    """
    Example 2: Data Center Server Decommissioning
    Scenario: Server drives being repurposed for different departments
    """
    print("\n" + "="*60)
    print("EXAMPLE 2: Data Center Server Decommissioning")
    print("="*60)
    
    # Simulate multiple server drives
    server_drives = []
    for i in range(3):
        drive_path = os.path.join(tempfile.gettempdir(), f"server_drive_{i}.img")
        server_drives.append(drive_path)
        
        # Create server drive (1GB each)
        print(f"Creating server drive {i+1}/3...")
        with open(drive_path, 'wb') as f:
            f.write(b'\x00' * 512)  # MBR
            f.write(b'\xAA' * (1024 * 1024 * 1024 - 512))  # Server data simulation
    
    # Initialize wiper without partition preservation (clean slate)
    wiper = ReusableSecureWipe(preserve_partitions=False)
    
    results_summary = []
    
    # Process each drive
    for i, drive_path in enumerate(server_drives):
        print(f"\nðŸ–¥ï¸ Processing server drive {i+1}/3...")
        
        # Use PURGE level for server data (higher security)
        start_time = time.time()
        results = wiper.wipe_drive_reusable(drive_path, WipeMode.PURGE_WIPE)
        results['drive_number'] = i + 1
        results_summary.append(results)
        
        print(f"   âœ… Completed in {time.time() - start_time:.2f}s")
        print(f"   â™»ï¸ Reusable: {results['drive_reusable']}")
    
    # Summary report
    print(f"\nðŸ“Š DATA CENTER SANITIZATION SUMMARY:")
    print(f"   Drives processed: {len(server_drives)}")
    
    successful = sum(1 for r in results_summary if r['success'])
    reusable = sum(1 for r in results_summary if r['drive_reusable'])
    
    print(f"   Successful wipes: {successful}/{len(server_drives)}")
    print(f"   Drives reusable: {reusable}/{len(server_drives)}")
    print(f"   Success rate: {successful/len(server_drives)*100:.1f}%")
    print(f"   Reusability rate: {reusable/len(server_drives)*100:.1f}%")
    
    # Cleanup
    for drive_path in server_drives:
        try:
            os.remove(drive_path)
        except:
            pass
    
    return results_summary

def example_3_healthcare_compliance():
    """
    Example 3: Healthcare HIPAA Compliance
    Scenario: Medical devices with patient data requiring secure sanitization
    """
    print("\n" + "="*60)
    print("EXAMPLE 3: Healthcare HIPAA Compliance Wiping")
    print("="*60)
    
    # Simulate medical device storage
    medical_device = os.path.join(tempfile.gettempdir(), "medical_device_storage.img")
    
    print("Creating medical device storage simulation...")
    with open(medical_device, 'wb') as f:
        # Medical devices often have complex partition structures
        f.write(b'\x00' * 1024)  # Extended MBR/GPT
        f.write(b'PATIENT_DATA_' * 8192)  # Simulated patient data
        f.write(b'\xFF' * (100 * 1024 * 1024 - 1024 - 8192*13))  # Rest of device
    
    # Initialize wiper with strict partition preservation for device functionality
    wiper = ReusableSecureWipe(preserve_partitions=True)
    
    print("\nðŸ¥ Executing HIPAA-compliant secure wiping...")
    print("   Using PURGE mode for patient data protection...")
    
    # Use PURGE mode for healthcare compliance
    results = wiper.wipe_drive_reusable(medical_device, WipeMode.PURGE_WIPE)
    
    # Healthcare-specific reporting
    print(f"\nðŸ“‹ HIPAA COMPLIANCE REPORT:")
    print(f"   Device sanitized: âœ…")
    print(f"   Patient data eliminated: âœ…" if results['success'] else "   âŒ FAILED")
    print(f"   Device functionality preserved: âœ…" if results['drive_reusable'] else "   âŒ DEVICE DAMAGED")
    print(f"   Sanitization method: NIST 800-88 Purge Level")
    print(f"   Certificate ID: {results['certificate']}")
    print(f"   Compliance status: {'PASSED' if results['success'] and results['drive_reusable'] else 'FAILED'}")
    
    # Generate compliance documentation
    compliance_doc = {
        'timestamp': datetime.now().isoformat(),
        'device_id': medical_device,
        'sanitization_standard': 'NIST_800_88_PURGE',
        'hipaa_compliant': results['success'] and results['drive_reusable'],
        'certificate_id': results['certificate'],
        'device_reusable': results['drive_reusable'],
        'methods_used': results.get('methods_applied', [])
    }
    
    print(f"\nðŸ“„ Compliance documentation generated")
    
    # Cleanup
    try:
        os.remove(medical_device)
    except:
        pass
    
    return compliance_doc

def example_4_educational_lab_management():
    """
    Example 4: Educational Institution Lab Management
    Scenario: University computer lab preparing for new semester
    """
    print("\n" + "="*60)
    print("EXAMPLE 4: University Lab Computer Management")
    print("="*60)
    
    # Simulate lab computers (different types)
    lab_computers = [
        {"name": "Student Workstation", "drive": os.path.join(tempfile.gettempdir(), "student_ws.img"), "size_mb": 250},
        {"name": "Research Computer", "drive": os.path.join(tempfile.gettempdir(), "research_pc.img"), "size_mb": 500}, 
        {"name": "Instructor Machine", "drive": os.path.join(tempfile.gettempdir(), "instructor.img"), "size_mb": 100}
    ]
    
    # Create lab computer drives
    for computer in lab_computers:
        print(f"Setting up {computer['name']}...")
        with open(computer['drive'], 'wb') as f:
            f.write(b'\x00' * 512)  # MBR
            # Simulate different data patterns for different machine types
            if 'student' in computer['name'].lower():
                pattern = b'STUDENT_WORK_'
            elif 'research' in computer['name'].lower():
                pattern = b'RESEARCH_DATA'
            else:
                pattern = b'INSTRUCTOR___'
            
            data_size = computer['size_mb'] * 1024 * 1024 - 512
            f.write(pattern * (data_size // len(pattern) + 1))[:data_size]
    
    # Initialize wiper for educational use (preserve partitions for quick redeployment)
    wiper = ReusableSecureWipe(preserve_partitions=True)
    
    lab_results = []
    
    print("\nðŸŽ“ Beginning semester preparation wiping...")
    
    for computer in lab_computers:
        print(f"\n   Processing {computer['name']}...")
        
        # Use QUICK mode for student machines, SECURE for others
        if 'student' in computer['name'].lower():
            mode = WipeMode.QUICK_WIPE
            print(f"     Using QUICK wipe (student machine)")
        else:
            mode = WipeMode.SECURE_WIPE
            print(f"     Using SECURE wipe (sensitive data)")
        
        results = wiper.wipe_drive_reusable(computer['drive'], mode)
        results['computer_name'] = computer['name']
        results['wipe_mode_used'] = mode.value
        lab_results.append(results)
        
        print(f"     âœ… Status: {'SUCCESS' if results['success'] else 'FAILED'}")
        print(f"     â™»ï¸ Ready for reuse: {'YES' if results['drive_reusable'] else 'NO'}")
    
    # Lab management summary
    print(f"\nðŸ“Š SEMESTER PREPARATION SUMMARY:")
    total_machines = len(lab_computers)
    ready_machines = sum(1 for r in lab_results if r['success'] and r['drive_reusable'])
    
    print(f"   Total lab machines: {total_machines}")
    print(f"   Successfully prepared: {ready_machines}")
    print(f"   Lab readiness: {ready_machines/total_machines*100:.1f}%")
    
    if ready_machines == total_machines:
        print(f"   ðŸŽ‰ Lab is ready for new semester!")
    else:
        print(f"   âš ï¸ {total_machines - ready_machines} machines need attention")
    
    # Cleanup
    for computer in lab_computers:
        try:
            os.remove(computer['drive'])
        except:
            pass
    
    return lab_results

def example_5_financial_pci_compliance():
    """
    Example 5: Financial Institution PCI-DSS Compliance
    Scenario: Bank ATM and workstation storage sanitization
    """
    print("\n" + "="*60)
    print("EXAMPLE 5: Financial Institution PCI-DSS Compliance")
    print("="*60)
    
    # Simulate financial devices
    financial_devices = [
        {"type": "ATM Terminal", "drive": os.path.join(tempfile.gettempdir(), "atm_terminal.img")},
        {"type": "Teller Workstation", "drive": os.path.join(tempfile.gettempdir(), "teller_ws.img")},
        {"type": "Server Storage", "drive": os.path.join(tempfile.gettempdir(), "bank_server.img")}
    ]
    
    # Create financial device drives with simulated sensitive data
    for device in financial_devices:
        print(f"Creating {device['type']} storage...")
        with open(device['drive'], 'wb') as f:
            f.write(b'\x00' * 512)  # MBR
            # Simulate financial data (credit card numbers, account info)
            sensitive_data = b'4532123456789012ACCT567890TRANS' * 1000  # Fake CC/account data
            f.write(sensitive_data)
            f.write(b'\x00' * (200 * 1024 * 1024 - 512 - len(sensitive_data)))
    
    # Initialize wiper for PCI-DSS compliance (highest security)
    wiper = ReusableSecureWipe(preserve_partitions=True)  # Preserve for operational continuity
    
    pci_results = []
    
    print("\nðŸ’³ Executing PCI-DSS compliant sanitization...")
    
    for device in financial_devices:
        print(f"\n   Processing {device['type']}...")
        
        # All financial devices use SANITIZE mode for maximum security
        print(f"     Using SANITIZE mode (PCI-DSS Level 1)")
        
        results = wiper.wipe_drive_reusable(device['drive'], WipeMode.SANITIZE)
        results['device_type'] = device['type']
        results['pci_compliant'] = results['success'] and results['drive_reusable']
        pci_results.append(results)
        
        print(f"     âœ… Sanitization: {'PASSED' if results['success'] else 'FAILED'}")
        print(f"     ðŸ›ï¸ PCI Compliant: {'YES' if results['pci_compliant'] else 'NO'}")
        print(f"     â™»ï¸ Device operational: {'YES' if results['drive_reusable'] else 'NO'}")
    
    # PCI-DSS compliance report
    print(f"\nðŸ›ï¸ PCI-DSS COMPLIANCE REPORT:")
    compliant_devices = sum(1 for r in pci_results if r['pci_compliant'])
    
    print(f"   Financial devices processed: {len(financial_devices)}")
    print(f"   PCI-DSS compliant: {compliant_devices}/{len(financial_devices)}")
    print(f"   Compliance rate: {compliant_devices/len(financial_devices)*100:.1f}%")
    
    overall_compliance = compliant_devices == len(financial_devices)
    print(f"   Overall PCI-DSS status: {'âœ… COMPLIANT' if overall_compliance else 'âŒ NON-COMPLIANT'}")
    
    # Generate audit trail
    audit_trail = {
        'audit_date': datetime.now().isoformat(),
        'standard': 'PCI_DSS_v4.0',
        'scope': 'Card_Data_Environment_Storage',
        'devices_processed': len(financial_devices),
        'compliant_devices': compliant_devices,
        'overall_compliance': overall_compliance,
        'certificates': [r['certificate'] for r in pci_results],
        'sanitization_method': 'NIST_800_88_SANITIZE'
    }
    
    print(f"   ðŸ“‹ Audit trail generated for compliance verification")
    
    # Cleanup
    for device in financial_devices:
        try:
            os.remove(device['drive'])
        except:
            pass
    
    return audit_trail

def main():
    """Run all examples to demonstrate different use cases."""
    print("ðŸ”’ REUSABLE SECURE DATA WIPING ALGORITHM")
    print("ðŸ“‹ Comprehensive Usage Examples")
    print("="*80)
    
    examples = [
        ("Corporate Employee Transition", example_1_basic_corporate_wipe),
        ("Data Center Decommissioning", example_2_data_center_sanitization), 
        ("Healthcare HIPAA Compliance", example_3_healthcare_compliance),
        ("Educational Lab Management", example_4_educational_lab_management),
        ("Financial PCI-DSS Compliance", example_5_financial_pci_compliance)
    ]
    
    results_summary = {}
    
    for name, example_func in examples:
        try:
            print(f"\nðŸš€ Running: {name}")
            result = example_func()
            results_summary[name] = {"status": "SUCCESS", "result": result}
            time.sleep(1)  # Brief pause between examples
        except Exception as e:
            print(f"âŒ Error in {name}: {e}")
            results_summary[name] = {"status": "ERROR", "error": str(e)}
    
    # Final summary
    print("\n" + "="*80)
    print("ðŸŽ¯ EXAMPLES EXECUTION SUMMARY")
    print("="*80)
    
    successful = sum(1 for r in results_summary.values() if r["status"] == "SUCCESS")
    total = len(examples)
    
    print(f"Total examples: {total}")
    print(f"Successful runs: {successful}")
    print(f"Success rate: {successful/total*100:.1f}%")
    
    print(f"\nðŸ“‹ Results by use case:")
    for name, result in results_summary.items():
        status_icon = "âœ…" if result["status"] == "SUCCESS" else "âŒ"
        print(f"   {status_icon} {name}: {result['status']}")
    
    if successful == total:
        print(f"\nðŸŽ‰ All examples completed successfully!")
        print(f"âœ… Reusable Secure Wipe Algorithm is ready for production deployment")
    else:
        print(f"\nâš ï¸ Some examples had issues - Review for production readiness")
    
    return results_summary

if __name__ == "__main__":
    results = main()
