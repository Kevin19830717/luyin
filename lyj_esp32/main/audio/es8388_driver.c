#include <stdint.h>
#include "driver/i2c.h"

#define ES8388_I2C_PORT I2C_NUM_0
#define ES8388_I2C_SCL 42
#define ES8388_I2C_SDA 41
#define ES8388_ADDR 0x20

static esp_err_t es8388_i2c_init(void) {
    static bool inited = false;
    if (inited) return ESP_OK;
    i2c_config_t conf = {
        .mode = I2C_MODE_MASTER,
        .sda_io_num = ES8388_I2C_SDA,
        .sda_pullup_en = true,
        .scl_io_num = ES8388_I2C_SCL,
        .scl_pullup_en = true,
        .master = { .clk_speed = 100000 },
        .clk_flags = 0,
    };
    esp_err_t ret = i2c_param_config(ES8388_I2C_PORT, &conf);
    if (ret != ESP_OK) return ret;
    ret = i2c_driver_install(ES8388_I2C_PORT, I2C_MODE_MASTER, 0, 0, 0);
    if (ret == ESP_OK) inited = true;
    return ret;
}

static esp_err_t es8388_write(uint8_t reg, uint8_t data) {
    i2c_cmd_handle_t cmd = i2c_cmd_link_create();
    i2c_master_start(cmd);
    i2c_master_write_byte(cmd, (ES8388_ADDR << 1) | I2C_MASTER_WRITE, true);
    i2c_master_write_byte(cmd, reg, true);
    i2c_master_write_byte(cmd, data, true);
    i2c_master_stop(cmd);
    esp_err_t ret = i2c_master_cmd_begin(ES8388_I2C_PORT, cmd, pdMS_TO_TICKS(100));
    i2c_cmd_link_delete(cmd);
    return ret;
}

int es8388_init_playback(void) {
    if (es8388_i2c_init() != ESP_OK) return -1;
    es8388_write(0x0c, 0x0c);
    es8388_write(0x17, 0x18);
    es8388_write(0x26, 0x00);
    es8388_write(0x27, 0x90);
    return 0;
}

int es8388_init_record(void) {
    if (es8388_i2c_init() != ESP_OK) return -1;
    es8388_write(0x0c, 0x0c);
    return 0;
}
