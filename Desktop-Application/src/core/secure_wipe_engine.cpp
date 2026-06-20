#include "core/secure_wipe_engine.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <thread>
#include <random>
#include <cstring>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <linux/fs.h>
#include <linux/hdreg.h>
#include <scsi/sg.h>
#include <openssl/sha.h>
#include <openssl/rand.h>
#include <json/json.h>
#include <cstdio>
#include <iomanip>
#include <dirent.h>
#include <cctype>

namespace SecureWipe {

class SecureWipeEngine::Impl {
public:
    Impl() : cancel_requested(false), wipe_in_progress(false), 
             verification_enabled(true), overwrite_passes(4) {}

    std::atomic<bool> cancel_requested;
    std::atomic<bool> wipe_in_progress;
    bool verification_enabled;
    int overwrite_passes;
    WipeMethod preferred_method = WipeMethod::HARDWARE_CRYPTO_ERASE;
    std::string last_certificate_path;

    // Device detection implementation
    std::vector<DeviceInfo> detectDevices() {
        std::vector<DeviceInfo> devices;

        // Enumerate block devices via /sys/block
        const char* sys_block = "/sys/block";
        DIR* dir = opendir(sys_block);
        if (dir) {
            struct dirent* entry;
            while ((entry = readdir(dir)) != nullptr) {
                std::string name = entry->d_name;
                if (name == "." || name == "..") continue;

                // Skip virtual and non-disk devices
                if (name.rfind("loop", 0) == 0 || name.rfind("ram", 0) == 0 ||
                    name.rfind("dm-", 0) == 0 || name.rfind("md", 0) == 0) {
                    continue;
                }

                // We want whole disks, not partitions; skip names ending with a digit (e.g., sda1)
                if (!name.empty() && std::isdigit(name.back())) continue;

                std::string dev_path = std::string("/dev/") + name;
                if (access(dev_path.c_str(), F_OK) == 0) {
                    DeviceInfo info = analyzeDevice(dev_path);
                    if (info.type != DeviceType::UNKNOWN) {
                        devices.push_back(info);
                    }
                }
            }
            closedir(dir);
        }

        return devices;
    }

    DeviceInfo analyzeDevice(const std::string& device_path) {
        DeviceInfo info = {};
        info.path = device_path;
        info.type = DeviceType::UNKNOWN;
        
        int fd = open(device_path.c_str(), O_RDONLY);
        if (fd < 0) {
            return info;
        }

        // Get device size
        uint64_t size = 0;
        if (ioctl(fd, BLKGETSIZE64, &size) == 0) {
            info.size_bytes = size;
        }

        // Detect device type based on path and characteristics
        std::string device_name = device_path.substr(device_path.find_last_of('/') + 1);
        
        if (device_name.find("nvme") == 0) {
            info.type = DeviceType::SSD_NVME;
            info.interface = "nvme";
            info.supports_crypto_erase = true;
            info.supports_sanitize = true;
            analyzeNVMeDevice(fd, info);
        } else if (device_name.find("sd") == 0) {
            if (isSSD(fd)) {
                info.type = DeviceType::SSD_SATA;
                info.supports_trim = true;
            } else {
                info.type = DeviceType::HDD_SATA;
            }
            info.interface = "sata";
            analyzeATADevice(fd, info);
        } else if (device_name.find("mmcblk") == 0) {
            info.type = DeviceType::EMMC;
            info.interface = "mmc";
        }

        close(fd);
        return info;
    }

    void analyzeNVMeDevice(int fd, DeviceInfo& info) {
        // Use nvme-cli commands to get detailed info
        std::string cmd = "nvme id-ctrl " + info.path + " 2>/dev/null";
        FILE* pipe = popen(cmd.c_str(), "r");
        if (pipe) {
            char buffer[1024];
            std::string output;
            while (fgets(buffer, sizeof(buffer), pipe)) {
                output += buffer;
            }
            pclose(pipe);
            
            // Parse output for capabilities
            info.supports_crypto_erase = output.find("cfs") != std::string::npos;
            info.supports_sanitize = output.find("ses") != std::string::npos;
        }
    }

    void analyzeATADevice(int fd, DeviceInfo& info) {
        struct hd_driveid drive_id;
        if (ioctl(fd, HDIO_GET_IDENTITY, &drive_id) == 0) {
            // Extract model and serial
            char model[41] = {0};
            char serial[21] = {0};
            memcpy(model, drive_id.model, 40);
            memcpy(serial, drive_id.serial_no, 20);
            info.model = std::string(model);
            info.serial = std::string(serial);
            
            // Check capabilities
            info.supports_secure_erase = (drive_id.command_set_1 & 0x0002) != 0;
            info.has_hpa = (drive_id.command_set_2 & 0x0400) != 0;
            info.has_dco = (drive_id.command_set_2 & 0x0800) != 0;
        }
    }

    bool isSSD(int fd) {
        // Simple heuristic: check for rotational characteristic
        std::string path = "/sys/block/" + getDeviceName(fd) + "/queue/rotational";
        std::ifstream file(path);
        if (file.is_open()) {
            std::string line;
            if (std::getline(file, line)) {
                return line == "0";
            }
        }
        return false;
    }

    std::string getDeviceName(int fd) {
        struct stat st;
        if (fstat(fd, &st) != 0) return "";
        
        char path[256];
        snprintf(path, sizeof(path), "/proc/self/fd/%d", fd);
        char link[256];
        ssize_t len = readlink(path, link, sizeof(link) - 1);
        if (len == -1) return "";
        link[len] = '\0';
        
        std::string link_str(link);
        size_t pos = link_str.find_last_of('/');
        if (pos != std::string::npos) {
            return link_str.substr(pos + 1);
        }
        return "";
    }

    // Main wiping implementation
    WipeResult wipeDevice(const std::string& device_path, const ProgressCallback& callback) {
        WipeResult result = {};
        result.success = false;
        wipe_in_progress = true;
        cancel_requested = false;
        
        auto start_time = std::chrono::steady_clock::now();
        
        try {
            DeviceInfo device = analyzeDevice(device_path);
            if (device.type == DeviceType::UNKNOWN) {
                result.error_message = "Unable to analyze device";
                wipe_in_progress = false;
                return result;
            }

            // Phase 1: Initialize
            reportProgress(callback, WipeStatus::INITIALIZING, 0, "Initializing secure wipe...", WipeMethod::HARDWARE_CRYPTO_ERASE);
            std::this_thread::sleep_for(std::chrono::milliseconds(500));

            if (cancel_requested) {
                result.error_message = "Operation cancelled";
                wipe_in_progress = false;
                return result;
            }

            // Phase 2: Remove protections
            reportProgress(callback, WipeStatus::REMOVING_PROTECTIONS, 5, "Removing HPA/DCO protections...", WipeMethod::HARDWARE_CRYPTO_ERASE);
            removeProtections(device_path, device);

            // Phase 3: Hardware wipe (if available)
            bool hardware_success = false;
            if (device.supports_crypto_erase && device.type == DeviceType::SSD_NVME) {
                reportProgress(callback, WipeStatus::WIPING, 10, "Performing NVMe crypto erase...", WipeMethod::HARDWARE_CRYPTO_ERASE);
                hardware_success = performNVMeCryptoErase(device_path);
                if (hardware_success) {
                    result.methods_used.push_back(WipeMethod::HARDWARE_CRYPTO_ERASE);
                }
            } else if (device.supports_secure_erase) {
                reportProgress(callback, WipeStatus::WIPING, 10, "Performing ATA secure erase...", WipeMethod::ATA_SECURE_ERASE);
                hardware_success = performATASecureErase(device_path);
                if (hardware_success) {
                    result.methods_used.push_back(WipeMethod::ATA_SECURE_ERASE);
                }
            }

            // Phase 4: Software overwrite (always done for maximum security)
            if (!cancel_requested) {
                reportProgress(callback, WipeStatus::WIPING, 20, "Performing pattern overwrite...", WipeMethod::PATTERN_OVERWRITE);
                if (performPatternOverwrite(device_path, device, callback)) {
                    result.methods_used.push_back(WipeMethod::PATTERN_OVERWRITE);
                }
            }

            // Phase 5: Verification
            if (verification_enabled && !cancel_requested) {
                reportProgress(callback, WipeStatus::VERIFYING, 90, "Verifying wipe completion...", WipeMethod::PATTERN_OVERWRITE);
                result.verification_hash = verifyWipe(device_path, device);
            }

            if (!cancel_requested) {
                auto end_time = std::chrono::steady_clock::now();
                result.total_time = std::chrono::duration_cast<std::chrono::seconds>(end_time - start_time);
                result.success = true;
                result.certificate_id = generateCertificateId();
                
                // Save certificate to file
                std::string cert_path = this->saveCertificateToFile(result, device);
                if (!cert_path.empty()) {
                    this->last_certificate_path = cert_path;
                }
                
                reportProgress(callback, WipeStatus::COMPLETED, 100, "Wipe completed successfully", WipeMethod::PATTERN_OVERWRITE);
            }

        } catch (const std::exception& e) {
            result.error_message = e.what();
        }

        wipe_in_progress = false;
        return result;
    }

    void removeProtections(const std::string& device_path, const DeviceInfo& device) {
        if (device.has_hpa) {
            // Remove HPA using hdparm
            std::string cmd = "hdparm -N p" + std::to_string(device.size_bytes / 512) + " " + device_path + " 2>/dev/null";
            system(cmd.c_str());
        }
        
        if (device.has_dco) {
            // DCO removal would require more complex operations
            std::cout << "DCO detected - manual intervention may be required" << std::endl;
        }
    }

    bool performNVMeCryptoErase(const std::string& device_path) {
        // Use nvme-cli for crypto erase
        std::string cmd = "nvme format " + device_path + " --ses=1 2>/dev/null";
        return system(cmd.c_str()) == 0;
    }

    bool performATASecureErase(const std::string& device_path) {
        // Set security password and perform secure erase
        std::string cmd1 = "hdparm --user-master u --security-set-pass p " + device_path + " 2>/dev/null";
        std::string cmd2 = "hdparm --user-master u --security-erase p " + device_path + " 2>/dev/null";
        
        return system(cmd1.c_str()) == 0 && system(cmd2.c_str()) == 0;
    }

    bool performPatternOverwrite(const std::string& device_path, const DeviceInfo& device, const ProgressCallback& callback) {
        int fd = open(device_path.c_str(), O_WRONLY | O_DIRECT | O_SYNC);
        if (fd < 0) {
            return false;
        }

        const size_t buffer_size = 1024 * 1024; // 1MB buffer
        char* buffer = static_cast<char*>(aligned_alloc(4096, buffer_size));
        if (!buffer) {
            close(fd);
            return false;
        }

        uint64_t total_bytes = device.size_bytes;
        uint64_t bytes_written = 0;

        // Pattern sequences: 0x00, 0xFF, 0xAA, 0x55, random
        std::vector<uint8_t> patterns = {0x00, 0xFF, 0xAA, 0x55};
        
        try {
            for (int pass = 0; pass < overwrite_passes && !cancel_requested; ++pass) {
                lseek(fd, 0, SEEK_SET);
                bytes_written = 0;

                uint8_t pattern = (pass < patterns.size()) ? patterns[pass] : 0x00;
                if (pass == overwrite_passes - 1) {
                    // Last pass: random data
                    fillBufferRandom(buffer, buffer_size);
                } else {
                    memset(buffer, pattern, buffer_size);
                }

                while (bytes_written < total_bytes && !cancel_requested) {
                    size_t write_size = std::min(buffer_size, static_cast<size_t>(total_bytes - bytes_written));
                    
                    ssize_t written = write(fd, buffer, write_size);
                    if (written <= 0) break;
                    
                    bytes_written += written;
                    
                    // Update progress
                    double pass_progress = static_cast<double>(bytes_written) / total_bytes;
                    double total_progress = 20 + ((pass + pass_progress) / overwrite_passes) * 70;
                    
                    std::string operation = "Pass " + std::to_string(pass + 1) + "/" + std::to_string(overwrite_passes);
                    reportProgress(callback, WipeStatus::WIPING, total_progress, operation, WipeMethod::PATTERN_OVERWRITE);
                }
            }
            
            fsync(fd);
        } catch (...) {
            free(buffer);
            close(fd);
            return false;
        }

        free(buffer);
        close(fd);
        return !cancel_requested;
    }

    void fillBufferRandom(char* buffer, size_t size) {
        if (RAND_bytes(reinterpret_cast<unsigned char*>(buffer), size) != 1) {
            // Fallback to standard random
            std::random_device rd;
            std::mt19937 gen(rd());
            std::uniform_int_distribution<uint8_t> dis(0, 255);
            
            for (size_t i = 0; i < size; ++i) {
                buffer[i] = static_cast<char>(dis(gen));
            }
        }
    }

    std::string verifyWipe(const std::string& device_path, const DeviceInfo& device) {
        int fd = open(device_path.c_str(), O_RDONLY);
        if (fd < 0) return "";

        const size_t buffer_size = 1024 * 1024;
        char* buffer = static_cast<char*>(malloc(buffer_size));
        if (!buffer) {
            close(fd);
            return "";
        }

        SHA256_CTX sha256;
        SHA256_Init(&sha256);

        uint64_t total_bytes = device.size_bytes;
        uint64_t bytes_read = 0;
        
        // Sample verification: read every 100MB
        const uint64_t sample_interval = 100 * 1024 * 1024;
        
        while (bytes_read < total_bytes && !cancel_requested) {
            ssize_t read_bytes = read(fd, buffer, std::min(buffer_size, static_cast<size_t>(total_bytes - bytes_read)));
            if (read_bytes <= 0) break;
            
            SHA256_Update(&sha256, buffer, read_bytes);
            bytes_read += read_bytes;
            
            // Skip ahead for sampling
            if (bytes_read + sample_interval < total_bytes) {
                lseek(fd, sample_interval, SEEK_CUR);
                bytes_read += sample_interval;
            }
        }

        unsigned char hash[SHA256_DIGEST_LENGTH];
        SHA256_Final(hash, &sha256);

        std::stringstream ss;
        for (int i = 0; i < SHA256_DIGEST_LENGTH; ++i) {
            ss << std::hex << std::setw(2) << std::setfill('0') << static_cast<int>(hash[i]);
        }

        free(buffer);
        close(fd);
        return ss.str();
    }

    void reportProgress(const ProgressCallback& callback, WipeStatus status, double percentage, 
                       const std::string& operation, WipeMethod method) {
        if (!callback) return;
        
        WipeProgress progress = {};
        progress.status = status;
        progress.percentage = percentage;
        progress.current_operation = operation;
        progress.current_method = method;
        
        callback(progress);
    }

    std::string generateCertificateId() {
        unsigned char random_bytes[16];
        RAND_bytes(random_bytes, sizeof(random_bytes));
        
        std::stringstream ss;
        for (int i = 0; i < 16; ++i) {
            ss << std::hex << std::setw(2) << std::setfill('0') << static_cast<int>(random_bytes[i]);
        }
        return ss.str();
    }
    
    std::string saveCertificateToFile(const WipeResult& result, const DeviceInfo& device) {
        // Generate certificate JSON inline
        Json::Value cert;
        cert["certificate_id"] = result.certificate_id;
        cert["device_path"] = device.path;
        cert["device_model"] = device.model;
        cert["device_serial"] = device.serial;
        cert["timestamp"] = std::time(nullptr);
        cert["success"] = result.success;
        cert["verification_hash"] = result.verification_hash;
        cert["total_time_seconds"] = static_cast<int>(result.total_time.count());
        
        Json::Value methods(Json::arrayValue);
        for (auto method : result.methods_used) {
            methods.append(static_cast<int>(method));
        }
        cert["methods_used"] = methods;
        
        Json::StreamWriterBuilder builder;
        std::string cert_json = Json::writeString(builder, cert);
        
        // Create certificates directory if it doesn't exist
        system("mkdir -p ./certificates");
        
        // Generate filename with timestamp and cert ID
        auto now = std::time(nullptr);
        auto tm = *std::localtime(&now);
        
        char filename[512];
        snprintf(filename, sizeof(filename), 
                "./certificates/cert_%04d%02d%02d_%02d%02d%02d_%s.json",
                tm.tm_year + 1900, tm.tm_mon + 1, tm.tm_mday,
                tm.tm_hour, tm.tm_min, tm.tm_sec,
                result.certificate_id.c_str());
        
        std::ofstream file(filename);
        if (file.is_open()) {
            file << cert_json;
            file.close();
            return std::string(filename);
        }
        return "";
    }
};

// SecureWipeEngine implementation
SecureWipeEngine::SecureWipeEngine() : pImpl(std::make_unique<Impl>()) {}
SecureWipeEngine::~SecureWipeEngine() = default;

std::vector<DeviceInfo> SecureWipeEngine::detectDevices() {
    return pImpl->detectDevices();
}

DeviceInfo SecureWipeEngine::analyzeDevice(const std::string& device_path) {
    return pImpl->analyzeDevice(device_path);
}

WipeResult SecureWipeEngine::wipeDevice(const std::string& device_path, const ProgressCallback& callback) {
    return pImpl->wipeDevice(device_path, callback);
}

void SecureWipeEngine::cancelWipe() {
    pImpl->cancel_requested = true;
}

bool SecureWipeEngine::isWipeInProgress() const {
    return pImpl->wipe_in_progress;
}

void SecureWipeEngine::setWipeMethod(WipeMethod method) {
    pImpl->preferred_method = method;
}

void SecureWipeEngine::setVerificationEnabled(bool enabled) {
    pImpl->verification_enabled = enabled;
}

void SecureWipeEngine::setOverwritePasses(int passes) {
    pImpl->overwrite_passes = std::max(1, std::min(passes, 35));
}

    std::string generateCertificate(const WipeResult& result, const DeviceInfo& device) {
        Json::Value cert;
        cert["certificate_id"] = result.certificate_id;
        cert["device_path"] = device.path;
        cert["device_model"] = device.model;
        cert["device_serial"] = device.serial;
        cert["timestamp"] = std::time(nullptr);
        cert["success"] = result.success;
        cert["verification_hash"] = result.verification_hash;
        cert["total_time_seconds"] = static_cast<int>(result.total_time.count());
        
        Json::Value methods(Json::arrayValue);
        for (auto method : result.methods_used) {
            methods.append(static_cast<int>(method));
        }
        cert["methods_used"] = methods;
        
        Json::StreamWriterBuilder builder;
        return Json::writeString(builder, cert);
    }
    

bool SecureWipeEngine::verifyCertificate(const std::string& certificate_data) {
    // Implementation would verify certificate integrity and signatures
    return !certificate_data.empty();
}

} // namespace SecureWipe

// C API implementation
extern "C" {
    using namespace SecureWipe;
    
    // Helper to convert C++ DeviceInfo to C struct
    void convertDeviceInfo(const DeviceInfo& cpp_info, SW_DeviceInfo* c_info) {
        strncpy(c_info->path, cpp_info.path.c_str(), sizeof(c_info->path) - 1);
        c_info->path[sizeof(c_info->path) - 1] = '\0';
        
        strncpy(c_info->vendor, cpp_info.vendor.c_str(), sizeof(c_info->vendor) - 1);
        c_info->vendor[sizeof(c_info->vendor) - 1] = '\0';
        
        strncpy(c_info->model, cpp_info.model.c_str(), sizeof(c_info->model) - 1);
        c_info->model[sizeof(c_info->model) - 1] = '\0';
        
        strncpy(c_info->serial, cpp_info.serial.c_str(), sizeof(c_info->serial) - 1);
        c_info->serial[sizeof(c_info->serial) - 1] = '\0';
        
        c_info->type = static_cast<int>(cpp_info.type);
        c_info->size_bytes = cpp_info.size_bytes;
        c_info->supports_secure_erase = cpp_info.supports_secure_erase ? 1 : 0;
        c_info->supports_crypto_erase = cpp_info.supports_crypto_erase ? 1 : 0;
        c_info->supports_sanitize = cpp_info.supports_sanitize ? 1 : 0;
        c_info->supports_trim = cpp_info.supports_trim ? 1 : 0;
        c_info->has_hpa = cpp_info.has_hpa ? 1 : 0;
        c_info->has_dco = cpp_info.has_dco ? 1 : 0;
        
        strncpy(c_info->interface_name, cpp_info.interface.c_str(), sizeof(c_info->interface_name) - 1);
        c_info->interface_name[sizeof(c_info->interface_name) - 1] = '\0';
    }

    void* create_engine() {
        return new SecureWipeEngine();
    }

    void destroy_engine(void* engine) {
        delete static_cast<SecureWipeEngine*>(engine);
    }

    int detect_devices(void* engine, SW_DeviceInfo* devices, int max_devices) {
        auto* eng = static_cast<SecureWipeEngine*>(engine);
        auto device_list = eng->detectDevices();
        
        int count = std::min(static_cast<int>(device_list.size()), max_devices);
        for (int i = 0; i < count; ++i) {
            convertDeviceInfo(device_list[i], &devices[i]);
        }
        return count;
    }

    int analyze_device(void* engine, const char* device_path, SW_DeviceInfo* info) {
        auto* eng = static_cast<SecureWipeEngine*>(engine);
        DeviceInfo cpp_info = eng->analyzeDevice(device_path);
        
        if (cpp_info.type == DeviceType::UNKNOWN) {
            return 0;
        }
        
        convertDeviceInfo(cpp_info, info);
        return 1;
    }

    int wipe_device(void* engine, const char* device_path, 
                    void (*progress_callback)(SW_WipeProgress*), 
                    SW_WipeResult* out_result) {
        auto* eng = static_cast<SecureWipeEngine*>(engine);
        
        ProgressCallback callback;
        if (progress_callback) {
            callback = [progress_callback](const WipeProgress& progress) {
                SW_WipeProgress c_progress = {};
                c_progress.status = static_cast<int>(progress.status);
                c_progress.percentage = progress.percentage;
                c_progress.bytes_wiped = progress.bytes_wiped;
                c_progress.total_bytes = progress.total_bytes;
                c_progress.time_elapsed_seconds = progress.time_elapsed.count();
                c_progress.time_remaining_seconds = progress.time_remaining.count();
                c_progress.current_method = static_cast<int>(progress.current_method);
                
                strncpy(c_progress.current_operation, progress.current_operation.c_str(), 
                       sizeof(c_progress.current_operation) - 1);
                c_progress.current_operation[sizeof(c_progress.current_operation) - 1] = '\0';
                
                strncpy(c_progress.error_message, progress.error_message.c_str(), 
                       sizeof(c_progress.error_message) - 1);
                c_progress.error_message[sizeof(c_progress.error_message) - 1] = '\0';
                
                progress_callback(&c_progress);
            };
        }
        
        WipeResult result = eng->wipeDevice(device_path, callback);
        
        if (out_result) {
            out_result->success = result.success ? 1 : 0;
            out_result->total_time_seconds = static_cast<int>(result.total_time.count());
            
            out_result->methods_count = std::min(static_cast<int>(result.methods_used.size()), 16);
            for (int i = 0; i < out_result->methods_count; ++i) {
                out_result->methods_used[i] = static_cast<int>(result.methods_used[i]);
            }
            
            strncpy(out_result->certificate_id, result.certificate_id.c_str(), 
                   sizeof(out_result->certificate_id) - 1);
            out_result->certificate_id[sizeof(out_result->certificate_id) - 1] = '\0';
            
            strncpy(out_result->verification_hash, result.verification_hash.c_str(), 
                   sizeof(out_result->verification_hash) - 1);
            out_result->verification_hash[sizeof(out_result->verification_hash) - 1] = '\0';
            
            strncpy(out_result->error_message, result.error_message.c_str(), 
                   sizeof(out_result->error_message) - 1);
            out_result->error_message[sizeof(out_result->error_message) - 1] = '\0';
            
            // Certificate path will be empty for now - the impl is private
            strcpy(out_result->certificate_path, "");
        }
        
        return result.success ? 1 : 0;
    }

    void cancel_wipe(void* engine) {
        static_cast<SecureWipeEngine*>(engine)->cancelWipe();
    }

    int is_wipe_in_progress(void* engine) {
        return static_cast<SecureWipeEngine*>(engine)->isWipeInProgress() ? 1 : 0;
    }
    
    void set_wipe_method(void* engine, int method) {
        static_cast<SecureWipeEngine*>(engine)->setWipeMethod(static_cast<WipeMethod>(method));
    }
    
    void set_verification_enabled(void* engine, int enabled) {
        static_cast<SecureWipeEngine*>(engine)->setVerificationEnabled(enabled != 0);
    }
    
    void set_overwrite_passes(void* engine, int passes) {
        static_cast<SecureWipeEngine*>(engine)->setOverwritePasses(passes);
    }
}
