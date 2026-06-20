#!/bin/bash

set -e

echo "=== Secure Wipe Desktop Application Build Script ==="
echo

# Check if running as root
if [[ $EUID -eq 0 ]]; then
   echo "❌ Please don't run this script as root"
   echo "   The script will ask for sudo when needed"
   exit 1
fi

# Install dependencies
echo "📦 Installing dependencies..."
echo "   This requires sudo access to install system packages"

if command -v pacman > /dev/null; then
    # Arch Linux
    echo "🐧 Detected Arch Linux"
    sudo pacman -S --needed cmake openssl jsoncpp python python-pyqt6
elif command -v apt > /dev/null; then
    # Ubuntu/Debian
    echo "🐧 Detected Debian/Ubuntu"
    sudo apt update
    sudo apt install -y cmake libssl-dev libjsoncpp-dev python3 python3-tk
elif command -v dnf > /dev/null; then
    # Fedora
    echo "🐧 Detected Fedora"
    sudo dnf install -y cmake openssl-devel jsoncpp-devel python3 python3-tkinter
else
    echo "⚠️ Unknown package manager. Please install manually:"
    echo "   - cmake"
    echo "   - OpenSSL development headers"
    echo "   - jsoncpp development headers"
    echo "   - Python 3 with tkinter"
fi

# Create build directory
echo "🔨 Setting up build environment..."
mkdir -p build
cd build

# Run CMake
echo "⚙️ Configuring build with CMake..."
cmake .. -DCMAKE_BUILD_TYPE=Release

# Build
echo "🔧 Building C++ library..."
make -j$(nproc)

cd ..

# Check if library was built
if [[ ! -f "build/libsecure_wipe_engine.so" ]]; then
    echo "❌ Build failed: libsecure_wipe_engine.so not found"
    exit 1
fi

echo "✅ Build successful!"
echo
echo "📁 Files created:"
echo "   - build/libsecure_wipe_engine.so (C++ kernel-level engine)"
echo "   - src/gui/secure_wipe_bridge.py (Python-C++ bridge)"
echo "   - src/gui/main.py (GUI application)"
echo
echo "🚀 To run the application:"
echo "   cd src/gui"
echo "   python3 main.py"
echo
echo "⚠️ Important: The application requires root privileges to wipe devices"
echo "   For testing device detection: python3 main.py"
echo "   For actual wiping: sudo python3 main.py"
echo
echo "🛠️ Development:"
echo "   - Test device detection: python3 src/gui/secure_wipe_bridge.py"
echo "   - Run with root for full functionality"
