cmake_minimum_required(VERSION 3.14)
project(SecureWipeDesktop LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

# Output directories
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY ${CMAKE_SOURCE_DIR}/build)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_SOURCE_DIR}/build)

# Sources
set(SRC
    src/core/secure_wipe_engine.cpp
)

set(HEADERS
    include/core/secure_wipe_engine.hpp
)

# Include directories
include_directories(${CMAKE_SOURCE_DIR}/include)

# Find dependencies
find_package(OpenSSL REQUIRED)
# jsoncpp (Arch package jsoncpp)
find_path(JSONCPP_INCLUDE_DIR json/json.h)
find_library(JSONCPP_LIBRARY jsoncpp)

if (NOT JSONCPP_INCLUDE_DIR OR NOT JSONCPP_LIBRARY)
    message(FATAL_ERROR "jsoncpp not found. Please install jsoncpp (e.g., sudo pacman -S jsoncpp)")
endif()

add_library(secure_wipe_engine SHARED ${SRC} ${HEADERS})

# Set the output library name to libsecure_wipe_engine.so in build dir
set_target_properties(secure_wipe_engine PROPERTIES
    OUTPUT_NAME secure_wipe_engine
)

# Link libraries
target_include_directories(secure_wipe_engine PRIVATE ${JSONCPP_INCLUDE_DIR})
target_link_libraries(secure_wipe_engine PRIVATE OpenSSL::SSL OpenSSL::Crypto ${JSONCPP_LIBRARY})

# For Linux-specific ioctls
if (UNIX AND NOT APPLE)
    target_compile_definitions(secure_wipe_engine PRIVATE _LINUX)
endif()

message(STATUS "Build type: ${CMAKE_BUILD_TYPE}")
message(STATUS "Library output: ${CMAKE_LIBRARY_OUTPUT_DIRECTORY}")

