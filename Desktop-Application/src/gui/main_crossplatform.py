#!/usr/bin/env python3
"""
Cross-platform PyQt6 GUI for Secure Wipe Desktop Application
Supports both Linux and Windows operating systems
"""

import sys
import os
import time
import threading
import platform
from datetime import datetime
from pathlib import Path

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, QWidget,
    QPushButton, QTableWidget, QTableWidgetItem, QProgressBar,
    QLabel, QMessageBox, QGroupBox, QTextEdit, QTabWidget,
    QHeaderView, QStatusBar, QToolBar, QSplitter, QFrame,
    QDialog, QFormLayout, QSpinBox, QCheckBox, QComboBox,
    QDialogButtonBox
)
from PyQt6.QtCore import (
    QTimer, QThread, pyqtSignal, Qt, QSize, QPropertyAnimation,
    QEasingCurve, QRect
)
from PyQt6.QtGui import (
    QIcon, QFont, QPixmap, QPalette, QColor, QAction,
    QPainter, QBrush, QLinearGradient
)

# Import our bridge - try patched version first, then cross-platform, then original
try:
    from secure_wipe_bridge_patched import SecureWipeEngineAsync, WipeProgress, WipeStatus, WipeResult, WipeMethod, DeviceType
    IS_WINDOWS = platform.system() == 'Windows'
    IS_LINUX = platform.system() == 'Linux'
    def is_admin():
        if IS_WINDOWS:
            try:
                import ctypes
                return ctypes.windll.shell32.IsUserAnAdmin()
            except:
                return False
        else:
            return os.geteuid() == 0 if hasattr(os, 'geteuid') else False
except ImportError:
    try:
        from secure_wipe_bridge_crossplatform import (
            SecureWipeEngineAsync, WipeProgress, WipeStatus, WipeResult, 
            WipeMethod, DeviceType, is_admin, IS_WINDOWS, IS_LINUX
        )
    except ImportError:
        # Fallback to original if cross-platform not available
        from secure_wipe_bridge import SecureWipeEngineAsync, WipeProgress, WipeStatus, WipeResult, WipeMethod, DeviceType
        IS_WINDOWS = False
        IS_LINUX = True
        def is_admin():
            return os.geteuid() == 0 if hasattr(os, 'geteuid') else False

class DeviceRefreshWorker(QThread):
    """Background thread for device detection"""
    devices_found = pyqtSignal(list)
    error_occurred = pyqtSignal(str)
    
    def __init__(self, engine):
        super().__init__()
        self.engine = engine
    
    def run(self):
        try:
            devices = self.engine.detect_devices()
            self.devices_found.emit(devices)
        except Exception as e:
            self.error_occurred.emit(str(e))

class WipeWorker(QThread):
    """Background thread for wiping operations"""
    progress_update = pyqtSignal(object)  # WipeProgress object
    wipe_finished = pyqtSignal(object)    # WipeResult object
    
    def __init__(self, engine, device_path):
        super().__init__()
        self.engine = engine
        self.device_path = device_path
    
    def run(self):
        def progress_callback(progress):
            self.progress_update.emit(progress)
        
        try:
            self.engine.start_wipe(self.device_path, progress_callback)
            
            # Wait for completion
            while self.engine.is_wipe_in_progress():
                time.sleep(0.1)
            
            result = self.engine.get_wipe_result()
            self.wipe_finished.emit(result)
            
        except Exception as e:
            # Create error result
            error_result = WipeResult(
                success=False,
                total_time_seconds=0,
                methods_used=[],
                certificate_id="",
                verification_hash="",
                error_message=str(e),
                certificate_path=""
            )
            self.wipe_finished.emit(error_result)

class SettingsDialog(QDialog):
    """Settings configuration dialog"""
    
    def __init__(self, parent, engine):
        super().__init__(parent)
        self.engine = engine
        self.setWindowTitle("Secure Wipe Settings")
        self.setModal(True)
        self.setFixedSize(500, 400)
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        
        # Wipe Method
        method_group = QGroupBox("Wipe Method")
        method_layout = QFormLayout()
        
        self.method_combo = QComboBox()
        self.method_combo.addItem("Hardware Crypto Erase (Fastest)", WipeMethod.HARDWARE_CRYPTO_ERASE)
        self.method_combo.addItem("ATA Secure Erase", WipeMethod.ATA_SECURE_ERASE)
        self.method_combo.addItem("NVMe Format", WipeMethod.NVME_FORMAT)
        self.method_combo.addItem("Pattern Overwrite (Most Secure)", WipeMethod.PATTERN_OVERWRITE)
        self.method_combo.addItem("Random Overwrite", WipeMethod.RANDOM_OVERWRITE)
        self.method_combo.addItem("Zero Fill", WipeMethod.ZERO_FILL)
        
        # Add Windows-specific methods if on Windows
        if IS_WINDOWS:
            self.method_combo.addItem("Windows Cipher", WipeMethod.WINDOWS_CIPHER)
            self.method_combo.addItem("Windows SDelete", WipeMethod.WINDOWS_SDELETE)
        
        method_layout.addRow("Method:", self.method_combo)
        method_group.setLayout(method_layout)
        
        # Verification
        verify_group = QGroupBox("Verification")
        verify_layout = QFormLayout()
        
        self.verify_checkbox = QCheckBox("Enable post-wipe verification")
        self.verify_checkbox.setChecked(True)
        verify_layout.addRow(self.verify_checkbox)
        verify_group.setLayout(verify_layout)
        
        # Overwrite Passes
        passes_group = QGroupBox("Overwrite Passes")
        passes_layout = QFormLayout()
        
        self.passes_spin = QSpinBox()
        self.passes_spin.setRange(1, 35)
        self.passes_spin.setValue(4)
        passes_layout.addRow("Number of passes:", self.passes_spin)
        passes_group.setLayout(passes_layout)
        
        # Buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept_settings)
        button_box.rejected.connect(self.reject)
        
        layout.addWidget(method_group)
        layout.addWidget(verify_group)
        layout.addWidget(passes_group)
        layout.addStretch()
        layout.addWidget(button_box)
        
        self.setLayout(layout)
    
    def accept_settings(self):
        try:
            method = self.method_combo.currentData()
            verification = self.verify_checkbox.isChecked()
            passes = self.passes_spin.value()
            
            self.engine.set_wipe_method(method)
            self.engine.set_verification_enabled(verification)
            self.engine.set_overwrite_passes(passes)
            
            QMessageBox.information(self, "Settings Applied", 
                                   f"Settings applied successfully!\n\n"
                                   f"Method: {self.method_combo.currentText()}\n"
                                   f"Verification: {'Enabled' if verification else 'Disabled'}\n"
                                   f"Passes: {passes}")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to apply settings: {e}")

class SecureWipeMainWindow(QMainWindow):
    """Main application window"""
    
    def __init__(self):
        super().__init__()
        self.engine = SecureWipeEngineAsync()
        self.wipe_worker = None
        self.refresh_worker = None
        
        self.init_ui()
        self.setup_timers()
        self.refresh_devices()
    
    def init_ui(self):
        self.setWindowTitle("Secure Wipe Desktop Application")
        self.setGeometry(100, 100, 1000, 700)
        self.setMinimumSize(800, 600)
        
        # Create central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QVBoxLayout()
        central_widget.setLayout(main_layout)
        
        # Create toolbar
        self.create_toolbar()
        
        # Create main content area
        self.create_main_content(main_layout)
        
        # Create status bar
        self.create_status_bar()
        
        # Apply styles
        self.apply_styles()
    
    def create_toolbar(self):
        toolbar = QToolBar()
        toolbar.setMovable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        
        # Refresh action
        refresh_action = QAction("🔄 Refresh Devices", self)
        refresh_action.setShortcut("F5")
        refresh_action.triggered.connect(self.refresh_devices)
        toolbar.addAction(refresh_action)
        
        toolbar.addSeparator()
        
        # Settings action
        settings_action = QAction("⚙️ Settings", self)
        settings_action.triggered.connect(self.open_settings)
        toolbar.addAction(settings_action)
        
        toolbar.addSeparator()
        
        # Certificates action
        certs_action = QAction("📄 Certificates", self)
        certs_action.triggered.connect(self.view_certificates)
        toolbar.addAction(certs_action)
        
        # Add platform indicator
        toolbar.addSeparator()
        platform_label = QLabel(f"  Platform: {platform.system()} ")
        platform_label.setStyleSheet("color: #666; font-weight: bold;")
        toolbar.addWidget(platform_label)
        
        self.addToolBar(toolbar)
    
    def create_main_content(self, main_layout):
        # Create splitter for main content
        splitter = QSplitter(Qt.Orientation.Vertical)
        
        # Top section - Device List
        top_widget = QWidget()
        top_layout = QVBoxLayout()
        top_widget.setLayout(top_layout)
        
        # Device list header
        header_layout = QHBoxLayout()
        device_label = QLabel("Connected Storage Devices")
        device_label.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        header_layout.addWidget(device_label)
        header_layout.addStretch()
        
        self.auto_refresh_label = QLabel("Auto-refresh: ON")
        self.auto_refresh_label.setStyleSheet("color: green; font-weight: bold;")
        header_layout.addWidget(self.auto_refresh_label)
        
        top_layout.addLayout(header_layout)
        
        # Device table
        self.device_table = QTableWidget()
        self.device_table.setColumnCount(7)
        self.device_table.setHorizontalHeaderLabels([
            "Device", "Type", "Size (GB)", "Model", "Serial", "Interface", "Features"
        ])
        
        # Configure table
        header = self.device_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        
        self.device_table.setAlternatingRowColors(True)
        self.device_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.device_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        
        top_layout.addWidget(self.device_table)
        
        # Control buttons
        button_layout = QHBoxLayout()
        
        self.wipe_button = QPushButton("🗑️ Start Secure Wipe")
        self.wipe_button.setEnabled(False)
        self.wipe_button.clicked.connect(self.start_wipe)
        self.wipe_button.setStyleSheet("""
            QPushButton {
                background-color: #d32f2f;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #b71c1c;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        
        self.cancel_button = QPushButton("❌ Cancel Operation")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_wipe)
        self.cancel_button.setStyleSheet("""
            QPushButton {
                background-color: #757575;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #424242;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        
        button_layout.addWidget(self.wipe_button)
        button_layout.addWidget(self.cancel_button)
        button_layout.addStretch()
        
        top_layout.addLayout(button_layout)
        
        # Enable/disable wipe button based on selection
        self.device_table.itemSelectionChanged.connect(self.on_device_selection_changed)
        
        # Bottom section - Progress and Log
        bottom_widget = QWidget()
        bottom_layout = QVBoxLayout()
        bottom_widget.setLayout(bottom_layout)
        
        # Progress section
        progress_group = QGroupBox("Operation Progress")
        progress_layout = QVBoxLayout()
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(True)
        progress_layout.addWidget(self.progress_bar)
        
        self.status_label = QLabel("Status: Ready")
        self.status_label.setStyleSheet("font-weight: bold; padding: 4px;")
        progress_layout.addWidget(self.status_label)
        
        self.operation_label = QLabel("Operation: None")
        progress_layout.addWidget(self.operation_label)
        
        progress_group.setLayout(progress_layout)
        bottom_layout.addWidget(progress_group)
        
        # Log section
        log_group = QGroupBox("Activity Log")
        log_layout = QVBoxLayout()
        
        self.log_text = QTextEdit()
        self.log_text.setMaximumHeight(150)
        self.log_text.setReadOnly(True)
        log_layout.addWidget(self.log_text)
        
        log_group.setLayout(log_layout)
        bottom_layout.addWidget(log_group)
        
        # Add to splitter
        splitter.addWidget(top_widget)
        splitter.addWidget(bottom_widget)
        splitter.setSizes([400, 200])
        
        main_layout.addWidget(splitter)
    
    def create_status_bar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        
        # Device count label
        self.device_count_label = QLabel("Devices: 0")
        self.status_bar.addWidget(self.device_count_label)
        
        # Admin status
        admin_status = "Administrator" if is_admin() else "Standard User"
        admin_label = QLabel(f"Mode: {admin_status}")
        admin_label.setStyleSheet(
            "color: green; font-weight: bold;" if is_admin() 
            else "color: orange; font-weight: bold;"
        )
        self.status_bar.addWidget(admin_label)
        
        self.status_bar.addPermanentWidget(QLabel("Ready"))
    
    def apply_styles(self):
        # Set application style
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #cccccc;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
            QTableWidget {
                alternate-background-color: #f8f8f8;
                background-color: white;
                border: 1px solid #cccccc;
            }
            QHeaderView::section {
                background-color: #e0e0e0;
                padding: 4px;
                border: 1px solid #cccccc;
                font-weight: bold;
            }
        """)
    
    def setup_timers(self):
        # Auto-refresh timer
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self.refresh_devices)
        self.refresh_timer.start(10000)  # Refresh every 10 seconds
    
    def log_message(self, message):
        """Add message to log with timestamp"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.append(f"[{timestamp}] {message}")
    
    def refresh_devices(self):
        """Refresh device list in background thread"""
        if self.refresh_worker and self.refresh_worker.isRunning():
            return
        
        self.log_message("Refreshing device list...")
        
        self.refresh_worker = DeviceRefreshWorker(self.engine)
        self.refresh_worker.devices_found.connect(self.on_devices_found)
        self.refresh_worker.error_occurred.connect(self.on_refresh_error)
        self.refresh_worker.start()
    
    def on_devices_found(self, devices):
        """Update device table with found devices"""
        self.device_table.setRowCount(len(devices))
        
        for row, device in enumerate(devices):
            # Device path - Show Windows-friendly format if on Windows
            device_path = device.path
            if IS_WINDOWS and hasattr(device, 'windows_path'):
                device_path = device.windows_path
            self.device_table.setItem(row, 0, QTableWidgetItem(device_path))
            
            # Device type
            type_item = QTableWidgetItem(device.type_name.replace('_', ' '))
            if device.type == DeviceType.SSD_NVME:
                type_item.setBackground(QColor("#e8f5e8"))  # Light green
            elif device.type == DeviceType.SSD_SATA:
                type_item.setBackground(QColor("#e3f2fd"))  # Light blue
            elif device.type in [DeviceType.HDD_SATA, DeviceType.HDD_SAS]:
                type_item.setBackground(QColor("#fff3e0"))  # Light orange
            
            self.device_table.setItem(row, 1, type_item)
            
            # Size
            size_gb = f"{device.size_gb:.1f}"
            self.device_table.setItem(row, 2, QTableWidgetItem(size_gb))
            
            # Model
            self.device_table.setItem(row, 3, QTableWidgetItem(device.model or "Unknown"))
            
            # Serial
            self.device_table.setItem(row, 4, QTableWidgetItem(device.serial or "N/A"))
            
            # Interface
            self.device_table.setItem(row, 5, QTableWidgetItem(device.interface.upper()))
            
            # Features
            features = []
            if device.supports_secure_erase:
                features.append("SecErase")
            if device.supports_crypto_erase:
                features.append("CryptoErase")
            if device.supports_trim:
                features.append("TRIM")
            if device.has_hpa:
                features.append("HPA")
            if device.has_dco:
                features.append("DCO")
            
            features_text = ", ".join(features) if features else "None"
            self.device_table.setItem(row, 6, QTableWidgetItem(features_text))
        
        # Update status
        self.device_count_label.setText(f"Devices: {len(devices)}")
        self.log_message(f"Found {len(devices)} storage devices")
    
    def on_refresh_error(self, error_msg):
        """Handle device refresh errors"""
        self.log_message(f"Error refreshing devices: {error_msg}")
        
        # Show different messages based on platform
        if IS_WINDOWS and not is_admin():
            QMessageBox.warning(self, "Device Detection Error", 
                               f"Failed to detect devices:\n{error_msg}\n\n"
                               "Please run this application as Administrator for full functionality.")
        elif IS_LINUX and not is_admin():
            QMessageBox.warning(self, "Device Detection Error", 
                               f"Failed to detect devices:\n{error_msg}\n\n"
                               "Please run with 'sudo' for full functionality.")
        else:
            QMessageBox.warning(self, "Device Detection Error", 
                               f"Failed to detect devices:\n{error_msg}")
    
    def on_device_selection_changed(self):
        """Handle device selection change"""
        has_selection = len(self.device_table.selectedItems()) > 0
        self.wipe_button.setEnabled(has_selection and not self.engine.is_wipe_in_progress())
    
    def start_wipe(self):
        """Start wiping selected device"""
        selected_row = self.device_table.currentRow()
        if selected_row < 0:
            return
        
        device_path = self.device_table.item(selected_row, 0).text()
        device_type = self.device_table.item(selected_row, 1).text()
        device_size = self.device_table.item(selected_row, 2).text()
        
        # Auto-select best wipe method based on device type
        self._auto_select_wipe_method(device_type)
        
        # Confirmation dialog
        reply = QMessageBox.question(
            self, 
            "Confirm Secure Wipe",
            f"⚠️ WARNING: This will PERMANENTLY destroy all data on:\n\n"
            f"Device: {device_path}\n"
            f"Type: {device_type}\n"
            f"Size: {device_size} GB\n\n"
            f"This operation is IRREVERSIBLE!\n\n"
            f"Do you want to continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply != QMessageBox.StandardButton.Yes:
            return
        
        # Check for admin privileges
        if not is_admin():
            if IS_WINDOWS:
                QMessageBox.critical(self, "Administrator Required",
                                   "This operation requires Administrator privileges.\n"
                                   "Please restart the application as Administrator.")
            else:
                QMessageBox.critical(self, "Root Required",
                                   "This operation requires root privileges.\n"
                                   "Please restart the application with 'sudo'.")
            return
        
        # Start wipe
        self.log_message(f"Starting secure wipe of {device_path}")
        self.log_message(f"Selected method: {self._get_current_wipe_method_name()}")
        self.wipe_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        
        # Stop auto-refresh during wipe
        self.refresh_timer.stop()
        self.auto_refresh_label.setText("Auto-refresh: PAUSED")
        self.auto_refresh_label.setStyleSheet("color: orange; font-weight: bold;")
        
        # Reset progress
        self.progress_bar.setValue(0)
        self.status_label.setText("Status: Initializing...")
        self.operation_label.setText("Operation: Starting wipe")
        
        # Start wipe worker
        self.wipe_worker = WipeWorker(self.engine, device_path)
        self.wipe_worker.progress_update.connect(self.on_progress_update)
        self.wipe_worker.wipe_finished.connect(self.on_wipe_finished)
        self.wipe_worker.start()
    
    def cancel_wipe(self):
        """Cancel ongoing wipe operation"""
        reply = QMessageBox.question(
            self,
            "Cancel Operation",
            "Are you sure you want to cancel the wipe operation?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self.engine.cancel_wipe()
            self.log_message("Wipe operation cancelled by user")
    
    def on_progress_update(self, progress):
        """Handle progress updates from wipe worker"""
        self.progress_bar.setValue(int(progress.percentage))
        self.status_label.setText(f"Status: {progress.status_name}")
        self.operation_label.setText(f"Operation: {progress.current_operation}")
        
        if progress.error_message:
            self.log_message(f"Error: {progress.error_message}")
    
    def on_wipe_finished(self, result):
        """Handle wipe completion"""
        self.wipe_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        
        # Resume auto-refresh after wipe
        self.refresh_timer.start(10000)
        self.auto_refresh_label.setText("Auto-refresh: ON")
        self.auto_refresh_label.setStyleSheet("color: green; font-weight: bold;")
        
        if result.success:
            self.progress_bar.setValue(100)
            self.status_label.setText("Status: Completed Successfully")
            self.operation_label.setText("Operation: Wipe completed")
            
            self.log_message(f"Wipe completed successfully in {result.total_time_seconds} seconds")
            self.log_message(f"Certificate ID: {result.certificate_id}")
            
            if result.certificate_path:
                self.log_message(f"Certificate saved: {result.certificate_path}")
            
            # Show success message
            msg = QMessageBox()
            msg.setIcon(QMessageBox.Icon.Information)
            msg.setWindowTitle("Wipe Completed")
            msg.setText("Secure wipe completed successfully!")
            msg.setDetailedText(
                f"Certificate ID: {result.certificate_id}\n"
                f"Time taken: {result.total_time_seconds} seconds\n"
                f"Methods used: {', '.join([m.name for m in result.methods_used])}\n"
                f"Verification hash: {result.verification_hash[:16]}...\n"
                f"Certificate: {result.certificate_path}"
            )
            msg.exec()
        else:
            self.status_label.setText("Status: Failed")
            self.operation_label.setText("Operation: Error occurred")
            
            self.log_message(f"Wipe failed: {result.error_message}")
            
            QMessageBox.critical(
                self,
                "Wipe Failed", 
                f"Secure wipe failed:\n\n{result.error_message}"
            )
    
    def open_settings(self):
        """Open settings dialog"""
        dialog = SettingsDialog(self, self.engine)
        dialog.exec()
    
    def view_certificates(self):
        """View certificates directory"""
        cert_dir = Path("./certificates")
        if cert_dir.exists():
            cert_files = list(cert_dir.glob("*.json"))
            if cert_files:
                file_list = "\n".join([f.name for f in cert_files])
                QMessageBox.information(
                    self,
                    "Certificates",
                    f"Certificate files ({len(cert_files)} found):\n\n{file_list}\n\n"
                    f"Location: {cert_dir.absolute()}"
                )
            else:
                QMessageBox.information(self, "Certificates", "No certificates found.")
        else:
            QMessageBox.information(self, "Certificates", "No certificates directory found.")
    
    def _auto_select_wipe_method(self, device_type: str):
        """Automatically select the best wipe method based on device type"""
        device_type_upper = device_type.upper()
        
        if "SSD" in device_type_upper or "NVME" in device_type_upper:
            # For SSDs/NVMe: Use secure erase or crypto erase if available
            if "NVME" in device_type_upper:
                self.engine.set_wipe_method(WipeMethod.NVME_FORMAT)
                self.log_message("Auto-selected: NVMe Format (best for NVMe SSDs)")
            else:
                self.engine.set_wipe_method(WipeMethod.ATA_SECURE_ERASE)
                self.log_message("Auto-selected: ATA Secure Erase (best for SATA SSDs)")
        elif "HDD" in device_type_upper:
            # For HDDs: Use overwrite methods
            self.engine.set_wipe_method(WipeMethod.PATTERN_OVERWRITE)
            self.engine.set_overwrite_passes(3)  # DoD 5220.22-M standard
            self.log_message("Auto-selected: Pattern Overwrite with 3 passes (best for HDDs)")
        elif "USB" in device_type_upper or "FLASH" in device_type_upper:
            # For USB flash drives
            self.engine.set_wipe_method(WipeMethod.ZERO_FILL)
            self.log_message("Auto-selected: Zero Fill (suitable for USB flash drives)")
        else:
            # Default fallback
            if IS_WINDOWS:
                self.engine.set_wipe_method(WipeMethod.WINDOWS_CIPHER)
                self.log_message("Auto-selected: Windows Cipher (default for Windows)")
            else:
                self.engine.set_wipe_method(WipeMethod.RANDOM_OVERWRITE)
                self.log_message("Auto-selected: Random Overwrite (default method)")
    
    def _get_current_wipe_method_name(self) -> str:
        """Get the name of the currently selected wipe method"""
        # This is a helper to show which method was selected
        # In a real implementation, you'd track this in the engine
        return "Auto-selected based on device type"

def main():
    # Set QT_QPA_PLATFORM_PLUGIN_PATH to ensure Qt can find its plugins
    # This is a common workaround for issues like "qt.qpa.plugin: Could not load the Qt platform plugin "xcb""
    # It's usually not needed if Qt is installed correctly, but can help in some environments.
    # The path usually points to the 'platforms' directory within Qt's installation.
    # A common path for system-wide Qt6 installations on Linux might be /usr/lib/x86_64-linux-gnu/qt6/plugins
    # or similar. If this path is incorrect, the issue might persist.
    if platform.system() == 'Linux':
        # First try to get the plugin path from the installed PyQt6 package itself
        try:
            import PyQt6
            pyqt6_dir = Path(PyQt6.__file__).parent
            venv_plugin_path = pyqt6_dir / "Qt6" / "plugins"
            if (venv_plugin_path / "platforms").exists():
                os.environ['QT_QPA_PLATFORM_PLUGIN_PATH'] = str(venv_plugin_path / "platforms")
                os.environ['QT_PLUGIN_PATH'] = str(venv_plugin_path)
        except Exception:
            pass

        # Fall back to common system-wide Qt plugin paths
        if 'QT_QPA_PLATFORM_PLUGIN_PATH' not in os.environ:
            possible_plugin_paths = [
                '/usr/lib/x86_64-linux-gnu/qt6/plugins',
                '/usr/lib/qt6/plugins',
                '/usr/lib64/qt6/plugins',
                '/usr/local/Qt6/plugins',
            ]
            for p in possible_plugin_paths:
                if os.path.exists(os.path.join(p, 'platforms')):
                    os.environ['QT_QPA_PLATFORM_PLUGIN_PATH'] = p
                    break
            else:
                print("Warning: Could not determine QT_QPA_PLATFORM_PLUGIN_PATH automatically. "
                      "You might need to set it manually if issues persist.", file=sys.stderr)

        # Prefer wayland if available, fall back to xcb
        if 'QT_QPA_PLATFORM' not in os.environ:
            if os.environ.get('WAYLAND_DISPLAY'):
                os.environ['QT_QPA_PLATFORM'] = 'wayland'
            elif os.environ.get('DISPLAY'):
                os.environ['QT_QPA_PLATFORM'] = 'xcb'
            
    app = QApplication(sys.argv)
    app.setApplicationName("Secure Wipe Desktop")
    app = QApplication(sys.argv)
    app.setApplicationName("Secure Wipe Desktop")
    app.setApplicationVersion("2.0")
    app.setOrganizationName("SIH Project")
    
    # Check for admin/root privileges
    if not is_admin():
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Icon.Warning)
        
        if IS_WINDOWS:
            msg.setWindowTitle("Administrator Privileges Recommended")
            msg.setText("This application requires Administrator privileges for full functionality.")
            msg.setInformativeText("Device detection will work, but wiping requires Administrator mode.\n\n"
                                 "Please right-click the application and select 'Run as administrator'.")
        else:
            msg.setWindowTitle("Root Privileges Required")
            msg.setText("This application requires root privileges for device wiping.")
            msg.setInformativeText("Device detection will work, but wiping requires 'sudo'.\n\n"
                                 "Please run: sudo python3 main_crossplatform.py")
        msg.exec()
    
    window = SecureWipeMainWindow()
    window.show()
    
    return app.exec()

if __name__ == "__main__":
    sys.exit(main())
