# For more information about build system see
# https://docs.espressif.com/projects/esp-idf/en/latest/api-guides/build-system.html
# The following five lines of boilerplate have to be in your project's
# CMakeLists in this exact order for cmake to work correctly
cmake_minimum_required(VERSION 3.5)

# 设置自定义分区表
set(PARTITION_TABLE_CSV "${CMAKE_CURRENT_SOURCE_DIR}/partitions-16MiB.csv")

include($ENV{IDF_PATH}/tools/cmake/project.cmake)

# 检测是否在构建bootloader
if(BOOTLOADER_BUILD)
    # 如果是bootloader构建，则使用bootloader目录
    project(esp32s3_bootloader)
    set(SUPPORTED_TARGETS esp32s3)
else()
    # 否则构建主应用程序
    project(audio_serial_transfer)
endif()