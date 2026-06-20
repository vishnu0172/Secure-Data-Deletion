#!/usr/bin/env python3
"""
Cross-platform test script for Secure Wipe Desktop Application
Tests basic functionality on both Linux and Windows
"""

import sys
import platform
import os

def test_platform_detection():
    """Test platform detection"""
    print("=== Platform Detection Test ===")
    print(f"Operating System: {platform.system()}")
    print(f"Platform: {platform.platform()}")
    print(f"Python Version: {sys.version}")
    print(f"Architecture: {platform.machine()}")
    print()

def test_imports():
    """Test if all required modules can be imported"""
    print("=== Import Test ===")
    
    modules_to_test = [
        ("PyQt6", "PyQt6.QtCore"),
        ("PyQt6 Widgets", "PyQt6.QtWidgets"),
        ("PyQt6 GUI", "PyQt6.QtGui"),
    ]
    
    for name, module in modules_to_test:
        try:
            __import__(module)
            print(f"✓ {name} imported successfully")
        except ImportError as e:
            print(f"✗ {name} import failed: {e}")
    
    print()

def test_permissions():
    """Test permission levels"""
    print("=== Permissions Test ===")
    
    if platform.system() == "Windows":
        try:
            import ctypes
            is_admin = ctypes.windll.shell32.IsUserAnAdmin()
            print(f"Administrator privileges: {'Yes' if is_admin else 'No'}")
            if not is_admin:
                print("  Hint: Right-click and 'Run as administrator' for full functionality")
        except:
            print("Could not determine admin status")
    else:
        try:
            is_root = os.geteuid() == 0
            print(f"Root privileges: {'Yes' if is_root else 'No'}")
            if not is_root:
                print("  Hint: Run with 'sudo' for full functionality")
        except AttributeError:
            print("Could not determine root status (not Unix-like system)")
    
    print()

def test_device_paths():
    """Test device path formats"""
    print("=== Device Path Format Test ===")
    
    if platform.system() == "Windows":
        print("Windows Physical Drive Paths:")
        for i in range(5):
            print(f"  \\\\.\\PhysicalDrive{i}")
        print("\nTo list actual drives, run:")
        print("  wmic diskdrive get DeviceID,Model,Size")
    else:
        print("Linux Device Paths:")
        import glob
        devices = glob.glob("/dev/sd?") + glob.glob("/dev/nvme?n?")
        if devices:
            for device in devices[:5]:
                print(f"  {device}")
        else:
            print("  No devices found (may need root)")
        print("\nTo list devices with details, run:")
        print("  lsblk -d -o NAME,SIZE,MODEL")
    
    print()

def test_bridge_import():
    """Test if the cross-platform bridge can be imported"""
    print("=== Bridge Import Test ===")
    
    try:
        # Add src/gui to path
        import sys
        from pathlib import Path
        gui_path = Path(__file__).parent / "src" / "gui"
        sys.path.insert(0, str(gui_path))
        
        # Try to import the cross-platform bridge
        from secure_wipe_bridge_crossplatform import (
            IS_WINDOWS, IS_LINUX, is_admin, get_library_path
        )
        
        print(f"✓ Cross-platform bridge imported successfully")
        print(f"  IS_WINDOWS: {IS_WINDOWS}")
        print(f"  IS_LINUX: {IS_LINUX}")
        print(f"  is_admin(): {is_admin()}")
        
        try:
            lib_path = get_library_path()
            print(f"  Library path: {lib_path}")
            if os.path.exists(lib_path):
                print(f"  ✓ Library found at {lib_path}")
            else:
                print(f"  ✗ Library not found at {lib_path}")
                print(f"    Build the C++ library first")
        except Exception as e:
            print(f"  Library path detection: {e}")
            
    except ImportError as e:
        print(f"✗ Failed to import cross-platform bridge: {e}")
        print("  Make sure secure_wipe_bridge_crossplatform.py exists in src/gui/")
    except Exception as e:
        print(f"✗ Unexpected error: {e}")
    
    print()

def test_gui_launch():
    """Test if GUI can be launched"""
    print("=== GUI Launch Test ===")
    
    try:
        from PyQt6.QtWidgets import QApplication
        app = QApplication([])
        print("✓ PyQt6 application can be created")
        print("  GUI should work on this system")
        app.quit()
    except ImportError:
        print("✗ PyQt6 not installed")
        print("  Install with: pip install PyQt6")
    except Exception as e:
        print(f"✗ Error creating application: {e}")
    
    print()

def main():
    """Run all tests"""
    print("=" * 50)
    print("SECURE WIPE DESKTOP - CROSS-PLATFORM TEST")
    print("=" * 50)
    print()
    
    test_platform_detection()
    test_imports()
    test_permissions()
    test_device_paths()
    test_bridge_import()
    test_gui_launch()
    
    print("=" * 50)
    print("TEST COMPLETE")
    print("=" * 50)
    
    if platform.system() == "Windows":
        print("\nNext steps for Windows:")
        print("1. Build the C++ library with Visual Studio")
        print("2. Run: python src\\gui\\main_crossplatform.py")
        print("3. To create executable: python build_windows.py")
    else:
        print("\nNext steps for Linux:")
        print("1. Build the C++ library: ./build.sh")
        print("2. Run: sudo python3 src/gui/main_crossplatform.py")

if __name__ == "__main__":
    main()
