#include "i2s_manager.h"
#include "esp_log.h"
#include <stdbool.h>
#include "driver/i2s.h"

static const char *TAG = "I2S_MANAGER";
static bool s_is_inited = false;

esp_err_t i2s_manager_init(void) {
    if (s_is_inited) {
        ESP_LOGI(TAG, "I2S already initialized");
        return ESP_OK;
    }

    i2s_config_t i2s_config = {
        .mode = I2S_MODE_MASTER | I2S_MODE_TX | I2S_MODE_RX, // Full Duplex
        .sample_rate = 16000,
        .bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT,
        .channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT,
        .communication_format = I2S_COMM_FORMAT_STAND_I2S,
        .intr_alloc_flags = 0, // Default interrupt priority
        .dma_buf_count = 8,
        .dma_buf_len = 512,
        .use_apll = false,
        .tx_desc_auto_clear = true, // Auto clear tx descriptor on underflow
        .fixed_mclk = 0,
        .mclk_multiple = I2S_MCLK_MULTIPLE_256,
    };

    i2s_pin_config_t pin_config = {
        .bck_io_num = I2S_BCK_IO,
        .ws_io_num = I2S_WS_IO,
        .data_out_num = I2S_DO_IO,
        .data_in_num = I2S_DI_IO,
        .mck_io_num = I2S_MCLK_IO,
    };

    // Install I2S driver
    esp_err_t ret = i2s_driver_install(I2S_NUM, &i2s_config, 0, NULL);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to install I2S driver: %s", esp_err_to_name(ret));
        // Try to uninstall and reinstall
        i2s_driver_uninstall(I2S_NUM);
        ret = i2s_driver_install(I2S_NUM, &i2s_config, 0, NULL);
        if (ret != ESP_OK) {
            ESP_LOGE(TAG, "Failed to reinstall I2S driver");
            return ret;
        }
    }

    // Set I2S pins
    ret = i2s_set_pin(I2S_NUM, &pin_config);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to set I2S pins: %s", esp_err_to_name(ret));
        return ret;
    }

    ESP_LOGI(TAG, "I2S initialized in Full Duplex mode");
    s_is_inited = true;
    return ESP_OK;
}

esp_err_t i2s_manager_deinit(void) {
    if (!s_is_inited) return ESP_OK;
    i2s_driver_uninstall(I2S_NUM);
    s_is_inited = false;
    return ESP_OK;
}