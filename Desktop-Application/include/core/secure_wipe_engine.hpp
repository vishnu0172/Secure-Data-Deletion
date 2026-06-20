#ifndef SECURE_WIPE_ENGINE_HPP
#define SECURE_WIPE_ENGINE_HPP

#include <string>
#include <vector>
#include <functional>
#include <memory>
#include <chrono>
#include <atomic>
#include <cstdint>

namespace SecureWipe {

enum class DeviceType {
    HDD_SATA,
    HDD_SAS,
    SSD_SATA,
    SSD_NVME,
    USB_FLASH,
    MEMORY_CARD,
    OPTICAL_DISC,
    EMMC,
    UFS,
    UNKNOWN
};

enum class WipeMethod {
    HARDWARE_CRYPTO_ERASE,
    ATA_SECURE_ERASE,
    NVME_FORMAT,
    NVME_SANITIZE,
    PATTERN_OVERWRITE,
    RANDOM_OVERWRITE,
    ZERO_FILL,
    TRIM_FILL
};

enum class WipeStatus {
    NOT_STARTED,
    INITIALIZING,
    ANALYZING_DEVICE,
    REMOVING_PROTECTIONS,
    WIPING,
    VERIFYING,
    COMPLETED,
    FAILED,
    CANCELLED
};

struct DeviceInfo {
    std::string path;
    std::string vendor;
    std::string model;
    std::string serial;
    DeviceType type;
    uint64_t size_bytes;
    bool supports_secure_erase;
    bool supports_crypto_erase;
    bool supports_sanitize;
    bool supports_trim;
    bool has_hpa;
    bool has_dco;
    std::string interface;
};

struct WipeProgress {
    WipeStatus status;
    double percentage;
    uint64_t bytes_wiped;
    uint64_t total_bytes;
    std::chrono::seconds time_elapsed;
    std::chrono::seconds time_remaining;
    WipeMethod current_method;
    std::string current_operation;
    std::string error_message;
};

struct WipeResult {
    bool success;
    std::chrono::seconds total_time;
    std::vector<WipeMethod> methods_used;
    std::string certificate_id;
    std::string verification_hash;
    std::string error_message;
};

// Progress callback function type
using ProgressCallback = std::function<void(const WipeProgress&)>;

class SecureWipeEngine {
public:
    SecureWipeEngine();
    ~SecureWipeEngine();

    // Device detection and analysis
    std::vector<DeviceInfo> detectDevices();
    DeviceInfo analyzeDevice(const std::string& device_path);
    
    // Core wiping functionality
    WipeResult wipeDevice(const std::string& device_path, 
                         const ProgressCallback& callback = nullptr);
    
    // Control operations
    void cancelWipe();
    bool isWipeInProgress() const;
    
    // Configuration
    void setWipeMethod(WipeMethod method);
    void setVerificationEnabled(bool enabled);
    void setOverwritePasses(int passes);
    
    // Certificate management
    std::string generateCertificate(const WipeResult& result, const DeviceInfo& device);
    bool verifyCertificate(const std::string& certificate_data);

private:
    class Impl;
    std::unique_ptr<Impl> pImpl;
};

// C API for Python bindings (stable ABI, POD structs)
extern "C" {
    // C-compatible enums mirror C++ enums
    enum SW_DeviceType {
        SW_HDD_SATA = 0,
        SW_HDD_SAS = 1,
        SW_SSD_SATA = 2,
        SW_SSD_NVME = 3,
        SW_USB_FLASH = 4,
        SW_MEMORY_CARD = 5,
        SW_OPTICAL_DISC = 6,
        SW_EMMC = 7,
        SW_UFS = 8,
        SW_UNKNOWN = 9
    };
    
    enum SW_WipeMethod {
        SW_HARDWARE_CRYPTO_ERASE = 0,
        SW_ATA_SECURE_ERASE = 1,
        SW_NVME_FORMAT = 2,
        SW_NVME_SANITIZE = 3,
        SW_PATTERN_OVERWRITE = 4,
        SW_RANDOM_OVERWRITE = 5,
        SW_ZERO_FILL = 6,
        SW_TRIM_FILL = 7
    };

    enum SW_WipeStatus {
        SW_NOT_STARTED = 0,
        SW_INITIALIZING = 1,
        SW_ANALYZING_DEVICE = 2,
        SW_REMOVING_PROTECTIONS = 3,
        SW_WIPING = 4,
        SW_VERIFYING = 5,
        SW_COMPLETED = 6,
        SW_FAILED = 7,
        SW_CANCELLED = 8
    };

    // Fixed-size C structs (no std::string)
    typedef struct {
        char path[256];
        char vendor[128];
        char model[128];
        char serial[128];
        int type; // SW_DeviceType
        uint64_t size_bytes;
        int supports_secure_erase;
        int supports_crypto_erase;
        int supports_sanitize;
        int supports_trim;
        int has_hpa;
        int has_dco;
        char interface_name[32];
    } SW_DeviceInfo;

    typedef struct {
        int status; // SW_WipeStatus
        double percentage;
        uint64_t bytes_wiped;
        uint64_t total_bytes;
        int time_elapsed_seconds;
        int time_remaining_seconds;
        int current_method; // SW_WipeMethod
        char current_operation[128];
        char error_message[256];
    } SW_WipeProgress;

    typedef struct {
        int success;
        int total_time_seconds;
        int methods_used[16];
        int methods_count;
        char certificate_id[64];
        char verification_hash[65];
        char error_message[256];
        char certificate_path[512];
    } SW_WipeResult;

    // Engine management
    void* create_engine();
    void destroy_engine(void* engine);

    // Device operations
    int detect_devices(void* engine, SW_DeviceInfo* devices, int max_devices);
    int analyze_device(void* engine, const char* device_path, SW_DeviceInfo* info);

    // Wiping operations
    int wipe_device(void* engine, const char* device_path,
                    void (*progress_callback)(SW_WipeProgress*),
                    SW_WipeResult* out_result);
    void cancel_wipe(void* engine);
    int is_wipe_in_progress(void* engine);

    // Configuration
    void set_wipe_method(void* engine, int method);
    void set_verification_enabled(void* engine, int enabled);
    void set_overwrite_passes(void* engine, int passes);
}

} // namespace SecureWipe

#endif // SECURE_WIPE_ENGINE_HPP
