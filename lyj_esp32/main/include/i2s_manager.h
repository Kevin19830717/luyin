#pragma once
#include "esp_err.h"
#include "driver/i2s.h"

// I2S Pin Configuration (DWESP32S3)
#define I2S_MCLK_IO 3
#define I2S_BCK_IO 46
#define I2S_WS_IO 9
#define I2S_DI_IO 14
#define I2S_DO_IO 10

#define I2S_NUM I2S_NUM_0

// Initialize I2S in Full Duplex mode (Master, TX + RX)
esp_err_t i2s_manager_init(void);

// Deinitialize I2S
esp_err_t i2s_manager_deinit(void);
