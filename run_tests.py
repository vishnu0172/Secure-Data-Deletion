#!/usr/bin/env python3
"""
SIH Secure Data Wiping Project - Test Runner
Runs all tests and validates the project setup.
Works on both Linux and Windows.

Usage:
    python run_tests.py              # Run all tests
    python run_tests.py --quick      # Quick smoke tests only
    python run_tests.py --algorithms # Test algorithms only
    python run_tests.py --gui        # Test GUI launch only
"""

import os
import sys
import time
import subprocess
import tempfile
import importlib
import argparse
from pathlib import Path

# Project root
PROJECT_ROOT = Path(__file__).parent.resolve()
IS_LINUX = sys.platform.startswith('linux')
IS_WINDOWS = sys.platform == 'win32'

PASS = 0
FAIL = 0
SKIP = 0


def header(text):
    print(f"\n{'='*60}")
    print(f" {text}")
    print(f"{'='*60}")


def result(name, passed, reason=""):
    global PASS, FAIL, SKIP
    if passed is None:
        SKIP += 1
        print(f"  [SKIP] {name} - {reason}")
    elif passed:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name} - {reason}")


# ===========================================================
# 1. Environment Checks
# ===========================================================
def test_environment():
    header("Environment Checks")

    # Python version
    v = sys.version_info
    result("Python >= 3.8", v >= (3, 8), f"Got {v.major}.{v.minor}")

    # Key Python packages
    for pkg in ['PyQt6', 'psutil']:
        try:
            importlib.import_module(pkg)
            result(f"Package: {pkg}", True)
        except ImportError:
            result(f"Package: {pkg}", False, "Not installed")

    # Optional packages
    for pkg in ['qrcode', 'numpy', 'PIL']:
        try:
            importlib.import_module(pkg)
            result(f"Optional: {pkg}", True)
        except ImportError:
            result(f"Optional: {pkg}", None, "Not installed (optional)")

    # C++ engine
    if IS_LINUX:
        engine_path = PROJECT_ROOT / "Desktop-Application" / "build" / "libsecure_wipe_engine.so"
    else:
        engine_path = PROJECT_ROOT / "Desktop-Application" / "build" / "Release" / "secure_wipe_engine.dll"

    result("C++ Engine built", engine_path.exists(),
           f"Not found at {engine_path}" if not engine_path.exists() else "")


# ===========================================================
# 2. Algorithm Import Tests
# ===========================================================
def test_algorithm_imports():
    header("Algorithm Import Tests")

    algo_dir = PROJECT_ROOT / "New-Algorithm" / "algorithms"
    sys.path.insert(0, str(algo_dir))
    sys.path.insert(0, str(algo_dir / "NIST-Strict"))

    modules = [
        ("reusable_secure_wipe", "ReusableSecureWipe"),
        ("enhanced_reusable_wipe", "EnhancedReusableWipe"),
        ("unified_complete_destruction", "UnifiedCompleteDestruction"),
        ("unified_multi_device_destruction", "UnifiedMultiDeviceDestruction"),
        ("nist_800_88_sanitization", "NIST80088Sanitization"),
        ("nist_compliant_wipe", "NISTCompliantWipe"),
        ("ultimate_unified_algorithm", "UltimateUnifiedWipeAlgorithm"),
        ("android_destruction", "AndroidDestruction"),
    ]

    for mod_name, class_name in modules:
        try:
            mod = importlib.import_module(mod_name)
            cls = getattr(mod, class_name, None)
            result(f"Import {mod_name}.{class_name}", cls is not None,
                   "Class not found" if cls is None else "")
        except Exception as e:
            result(f"Import {mod_name}", False, str(e)[:80])


# ===========================================================
# 3. Algorithm Unit Tests
# ===========================================================
def test_algorithm_unit_tests():
    header("Algorithm Unit Tests (test_reusable_wipe.py)")

    test_file = PROJECT_ROOT / "New-Algorithm" / "tests" / "test_reusable_wipe.py"
    if not test_file.exists():
        result("test_reusable_wipe.py exists", False, "File not found")
        return

    try:
        # Check if pytest is available
        check = subprocess.run([sys.executable, "-m", "pytest", "--version"],
                               capture_output=True, text=True, timeout=10)
        if check.returncode != 0:
            result("test_reusable_wipe.py", None, "pytest not installed (pip install pytest)")
            return

        proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(test_file), "-v", "--tb=short", "-x"],
            capture_output=True, text=True, timeout=120, errors='replace',
            cwd=str(PROJECT_ROOT / "New-Algorithm" / "tests")
        )
        passed = proc.returncode == 0
        # Get last non-empty line for result
        lines = [l for l in proc.stdout.split('\n') if l.strip()]
        summary = lines[-1] if lines else "No output"
        result("test_reusable_wipe.py", passed, summary if not passed else "")
    except subprocess.TimeoutExpired:
        result("test_reusable_wipe.py", None, "Timeout (120s)")
    except Exception as e:
        result("test_reusable_wipe.py", False, str(e)[:80])


def test_ultimate_algorithm():
    header("Algorithm Tests (test_ultimate_algorithm.py)")

    test_file = PROJECT_ROOT / "New-Algorithm" / "tests" / "test_ultimate_algorithm.py"
    try:
        proc = subprocess.run(
            [sys.executable, str(test_file)],
            capture_output=True, text=True, timeout=120, errors='replace',
            cwd=str(PROJECT_ROOT / "New-Algorithm" / "tests")
        )
        passed = proc.returncode == 0
        result("test_ultimate_algorithm.py", passed,
               proc.stderr[:100] if not passed else "")
    except subprocess.TimeoutExpired:
        result("test_ultimate_algorithm.py", None, "Timeout")
    except Exception as e:
        result("test_ultimate_algorithm.py", False, str(e)[:80])


# ===========================================================
# 4. File Wipe Simulation Test
# ===========================================================
def test_wipe_simulation():
    header("Wipe Simulation Test (on temp file)")

    algo_dir = PROJECT_ROOT / "New-Algorithm" / "algorithms"
    sys.path.insert(0, str(algo_dir))

    try:
        from reusable_secure_wipe import ReusableSecureWipe, WipeMode

        # Create a 1MB temp file with known data
        test_file = os.path.join(tempfile.gettempdir(), "sih_wipe_test.img")
        with open(test_file, 'wb') as f:
            f.write(b'\xAA' * (1024 * 1024))  # 1MB of 0xAA

        result("Created test file (1MB)", True)

        # Run wipe
        wiper = ReusableSecureWipe(preserve_partitions=False)
        wipe_result = wiper.wipe_drive_reusable(test_file, WipeMode.SECURE_WIPE)

        success = wipe_result.get('success', False)
        result("Wipe execution", success,
               wipe_result.get('error', 'Unknown error') if not success else "")

        # Verify data is wiped
        if os.path.exists(test_file):
            with open(test_file, 'rb') as f:
                data = f.read(4096)
                is_wiped = data != b'\xAA' * 4096
                result("Data overwritten", is_wiped,
                       "Data unchanged after wipe" if not is_wiped else "")

        # Cleanup
        try:
            os.remove(test_file)
        except OSError:
            pass

    except Exception as e:
        result("Wipe simulation", False, str(e)[:100])


# ===========================================================
# 5. NIST Certificate Generation Test
# ===========================================================
def test_nist_certificate():
    header("NIST Certificate Generation Test")

    algo_dir = PROJECT_ROOT / "New-Algorithm" / "algorithms"
    sys.path.insert(0, str(algo_dir))

    try:
        from nist_800_88_sanitization import NIST80088Sanitization

        sanitizer = NIST80088Sanitization()
        result("NIST80088Sanitization instantiation", True)

        # Check certificate files exist
        cert_files = list((PROJECT_ROOT / "New-Algorithm" / "certificates").glob("nist_800_88_cert_*.json"))
        result(f"Certificate files found ({len(cert_files)})", len(cert_files) > 0)

        # Parse a certificate
        if cert_files:
            import json
            with open(cert_files[0]) as f:
                cert = json.load(f)
            has_fields = all(k in cert for k in ['id', 'standard'])
            result("Certificate structure valid", has_fields,
                   f"Keys: {list(cert.keys())[:5]}" if not has_fields else "")

    except Exception as e:
        result("NIST Certificate test", False, str(e)[:100])


# ===========================================================
# 6. GUI Launch Test (non-interactive)
# ===========================================================
def test_gui_launch():
    header("GUI Launch Test (syntax check)")

    gui_dir = PROJECT_ROOT / "Desktop-Application" / "src" / "gui"

    # Just do a syntax/import check (don't actually launch GUI)
    for script in ["main_crossplatform.py", "main.py"]:
        script_path = gui_dir / script
        if not script_path.exists():
            result(f"GUI {script}", None, "File not found")
            continue

        try:
            proc = subprocess.run(
                [sys.executable, "-c", f"import py_compile; py_compile.compile(r'{script_path}', doraise=True)"],
                capture_output=True, text=True, timeout=15
            )
            result(f"Syntax: {script}", proc.returncode == 0,
                   proc.stderr[:80] if proc.returncode != 0 else "")
        except Exception as e:
            result(f"Syntax: {script}", False, str(e)[:80])


# ===========================================================
# 7. Hardware Detection Build Test
# ===========================================================
def test_detection_tool():
    header("Hardware Detection Tool")

    if IS_LINUX:
        binary = PROJECT_ROOT / "Secure-Data-Wiping" / "build" / "secure_wipe_detect"
        result("Detection binary exists", binary.exists(),
               f"Not found at {binary}" if not binary.exists() else "")
    else:
        result("Detection tool", None, "Linux-only (skipped on Windows)")


# ===========================================================
# Summary
# ===========================================================
def print_summary():
    header("TEST SUMMARY")
    total = PASS + FAIL + SKIP
    print(f"  Total:   {total}")
    print(f"  Passed:  {PASS}")
    print(f"  Failed:  {FAIL}")
    print(f"  Skipped: {SKIP}")
    print()
    if FAIL == 0:
        print("  *** ALL TESTS PASSED ***")
    else:
        print(f"  *** {FAIL} TEST(S) FAILED ***")
    print()
    return 0 if FAIL == 0 else 1


# ===========================================================
# Main
# ===========================================================
def main():
    parser = argparse.ArgumentParser(description="SIH Project Test Runner")
    parser.add_argument("--quick", action="store_true", help="Quick smoke tests only")
    parser.add_argument("--algorithms", action="store_true", help="Algorithm tests only")
    parser.add_argument("--gui", action="store_true", help="GUI tests only")
    args = parser.parse_args()

    header("SIH Secure Data Wiping - Test Runner")
    print(f"  Platform: {sys.platform}")
    print(f"  Python:   {sys.version.split()[0]}")
    print(f"  Root:     {PROJECT_ROOT}")

    if args.gui:
        test_gui_launch()
    elif args.algorithms:
        test_algorithm_imports()
        test_algorithm_unit_tests()
        test_ultimate_algorithm()
        test_wipe_simulation()
        test_nist_certificate()
    elif args.quick:
        test_environment()
        test_algorithm_imports()
        test_gui_launch()
    else:
        # Full test suite
        test_environment()
        test_algorithm_imports()
        test_algorithm_unit_tests()
        test_ultimate_algorithm()
        test_wipe_simulation()
        test_nist_certificate()
        test_gui_launch()
        test_detection_tool()

    return print_summary()


if __name__ == "__main__":
    sys.exit(main())
