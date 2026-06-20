#!/usr/bin/env python3
"""
Windows build script for Secure Wipe Desktop Application
Creates a standalone executable using PyInstaller
"""

import os
import sys
import shutil
import subprocess
from pathlib import Path

def clean_build_dirs():
    """Clean previous build directories"""
    dirs_to_clean = ['build', 'dist', '__pycache__']
    for dir_name in dirs_to_clean:
        if os.path.exists(dir_name):
            print(f"Removing {dir_name}...")
            shutil.rmtree(dir_name)

def install_requirements():
    """Install Python requirements"""
    print("Installing Python requirements...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=True)

def create_spec_file():
    """Create PyInstaller spec file for Windows"""
    spec_content = """
# -*- mode: python ; coding: utf-8 -*-

import sys
import os
from pathlib import Path

block_cipher = None

# Get the root directory
ROOT = Path('.').absolute()

a = Analysis(
    ['src/gui/main_crossplatform.py'],
    pathex=[str(ROOT / 'src' / 'gui')],
    binaries=[
        # Add the secure wipe DLL when it's built
        # ('build/Release/secure_wipe_engine.dll', '.'),
    ],
    datas=[
        # Add any data files here
        # ('certificates', 'certificates'),
    ],
    hiddenimports=[
        'PyQt6',
        'PyQt6.QtCore',
        'PyQt6.QtGui',
        'PyQt6.QtWidgets',
        'secure_wipe_bridge_crossplatform',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='SecureWipeDesktop',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # Set to True for console output during development
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    uac_admin=True,  # Request admin privileges on Windows
    icon='assets/icon.ico' if os.path.exists('assets/icon.ico') else None,
)
"""
    
    with open('SecureWipeDesktop.spec', 'w') as f:
        f.write(spec_content)
    print("Created PyInstaller spec file")

def build_executable():
    """Build the Windows executable"""
    print("Building Windows executable...")
    
    # Run PyInstaller
    subprocess.run([
        sys.executable, "-m", "PyInstaller",
        "--clean",
        "--noconfirm",
        "SecureWipeDesktop.spec"
    ], check=True)
    
    print("Build complete! Executable is in the 'dist' folder")

def create_installer_script():
    """Create an Inno Setup script for Windows installer"""
    inno_script = """
[Setup]
AppName=Secure Wipe Desktop
AppVersion=2.0
AppPublisher=SIH Project
AppPublisherURL=https://github.com/yourproject
AppSupportURL=https://github.com/yourproject/issues
DefaultDirName={autopf}\\SecureWipeDesktop
DefaultGroupName=Secure Wipe Desktop
AllowNoIcons=yes
LicenseFile=LICENSE.txt
OutputDir=installer
OutputBaseFilename=SecureWipeDesktop_Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\\SecureWipeDesktop.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "build\\Release\\secure_wipe_engine.dll"; DestDir: "{app}"; Flags: ignoreversion; Check: FileExists(ExpandConstant('{src}\\build\\Release\\secure_wipe_engine.dll'))
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
; Add other files as needed

[Icons]
Name: "{group}\\Secure Wipe Desktop"; Filename: "{app}\\SecureWipeDesktop.exe"
Name: "{group}\\{cm:UninstallProgram,Secure Wipe Desktop}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\\Secure Wipe Desktop"; Filename: "{app}\\SecureWipeDesktop.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\\SecureWipeDesktop.exe"; Description: "{cm:LaunchProgram,Secure Wipe Desktop}"; Flags: nowait postinstall skipifsilent runascurrentuser
"""
    
    with open('installer_script.iss', 'w') as f:
        f.write(inno_script)
    print("Created Inno Setup installer script")

def main():
    """Main build process"""
    print("=== Secure Wipe Desktop - Windows Build Script ===\n")
    
    # Check if we're on Windows
    if sys.platform != 'win32':
        print("Warning: This script is designed for Windows.")
        print("You're currently on:", sys.platform)
        response = input("Continue anyway? (y/n): ")
        if response.lower() != 'y':
            return
    
    try:
        # Step 1: Clean old builds
        clean_build_dirs()
        
        # Step 2: Install requirements
        install_requirements()
        
        # Step 3: Create PyInstaller spec file
        create_spec_file()
        
        # Step 4: Build executable
        build_executable()
        
        # Step 5: Create installer script (optional)
        create_installer_script()
        
        print("\n=== Build Complete ===")
        print("Executable location: dist/SecureWipeDesktop.exe")
        print("\nTo create an installer:")
        print("1. Install Inno Setup from: https://jrsoftware.org/isdl.php")
        print("2. Open installer_script.iss in Inno Setup")
        print("3. Compile to create the installer")
        
    except subprocess.CalledProcessError as e:
        print(f"\nError during build: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\nUnexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
