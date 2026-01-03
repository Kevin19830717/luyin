rm -rf managed_components
idf.py fullclean
idf.py build#include "driver/gpio.h" // 添加GPIO驱动头文件
#include "freertos/FreRTOS.h" // 添加FreeRTOS头文件
#include "esp_err.h" // 添加ESP错误处理头文件
#include "nvs_flash.h" // 添加NVS闪存头文件