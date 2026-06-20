#!/bin/bash
# =============================================================================
# SIH Secure Data Wiping Project - Linux VM Setup & Build Script
# Tested on: Ubuntu 22.04/24.04 LTS, Arch Linux, Fedora 38+
# =============================================================================

set -e

echo "=============================================="
echo " SIH Secure Data Wiping - Linux Setup"
echo "=============================================="

# Detect distro
if [ -f /etc/os-release ]; then
    . /etc/os-release
    DISTRO=$ID
else
    DISTRO="unknown"
fi

echo "[INFO] Detected distro: $DISTRO"

# -------------------------------------------
# 1. Install system dependencies
# -------------------------------------------
echo ""
echo "[STEP 1] Installing system dependencies..."

case $DISTRO in
    ubuntu|debian|pop|linuxmint)
        sudo apt update
        sudo apt install -y \
            build-essential cmake g++ \
            libssl-dev libjsoncpp-dev \
            python3 python3-pip python3-venv \
            hdparm nvme-cli smartmontools \
            adb fastboot \
            testdisk
        ;;
    arch|manjaro|endeavouros)
        sudo pacman -Syu --noconfirm
        sudo pacman -S --needed --noconfirm \
            base-devel cmake openssl jsoncpp \
            python python-pip \
            hdparm nvme-cli smartmontools \
            android-tools \
            testdisk
        ;;
    fedora|rhel|centos)
        sudo dnf install -y \
            gcc-c++ cmake openssl-devel jsoncpp-devel \
            python3 python3-pip \
            hdparm nvme-cli smartmontools \
            android-tools \
            testdisk
        ;;
    *)
        echo "[WARN] Unknown distro '$DISTRO'. Install manually:"
        echo "  cmake, g++, libssl-dev, libjsoncpp-dev, python3, python3-pip"
        echo "  hdparm, nvme-cli, smartmontools, adb, testdisk"
        ;;
esac

# -------------------------------------------
# 2. Set up Python virtual environment
# -------------------------------------------
echo ""
echo "[STEP 2] Setting up Python virtual environment..."

VENV_DIR="$(dirname "$0")/.venv"
python3 -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"

echo "[INFO] Python: $(python3 --version)"
echo "[INFO] Venv: $VENV_DIR"

# -------------------------------------------
# 3. Install Python dependencies
# -------------------------------------------
echo ""
echo "[STEP 3] Installing Python dependencies..."

pip install --upgrade pip

# Desktop Application dependencies
pip install -r "$(dirname "$0")/Desktop-Application/requirements.txt"

# New Algorithm dependencies
pip install -r "$(dirname "$0")/New-Algorithm/requirements.txt"

# -------------------------------------------
# 4. Build C++ Secure Wipe Engine
# -------------------------------------------
echo ""
echo "[STEP 4] Building C++ Secure Wipe Engine..."

cd "$(dirname "$0")/Desktop-Application"
mkdir -p build
cd build
cmake .. -DCMAKE_BUILD_TYPE=Release
make -j$(nproc)
cd ../..

if [ -f "Desktop-Application/build/libsecure_wipe_engine.so" ]; then
    echo "[SUCCESS] C++ engine built: Desktop-Application/build/libsecure_wipe_engine.so"
else
    echo "[WARN] C++ engine build may have failed. The Python GUI can still run in demo mode."
fi

# -------------------------------------------
# 5. Build Secure-Data-Wiping detection tool
# -------------------------------------------
echo ""
echo "[STEP 5] Building hardware detection tool..."

cd "$(dirname "$0")/Secure-Data-Wiping"
mkdir -p build
cd build
cmake .. -DCMAKE_BUILD_TYPE=Release
make -j$(nproc)
cd ../..

if [ -f "Secure-Data-Wiping/build/secure_wipe_detect" ]; then
    echo "[SUCCESS] Detection tool built: Secure-Data-Wiping/build/secure_wipe_detect"
else
    echo "[WARN] Detection tool build may have failed."
fi

# -------------------------------------------
# Done
# -------------------------------------------
echo ""
echo "=============================================="
echo " Setup Complete!"
echo "=============================================="
echo ""
echo " To activate the environment:"
echo "   source .venv/bin/activate"
echo ""
echo " To run the GUI:"
echo "   cd Desktop-Application/src/gui"
echo "   python3 main_crossplatform.py"
echo ""
echo " To run algorithms (test mode):"
echo "   cd New-Algorithm"
echo "   python3 test_reusable_wipe.py"
echo "   python3 test_ultimate_algorithm.py"
echo ""
echo " To run hardware detection:"
echo "   sudo Secure-Data-Wiping/build/secure_wipe_detect"
echo ""
