/**
 ****************************************************************************************************
 * @file        ap3216c.c
 * @author      正点原子团队(ALIENTEK)
 * @version     V1.0
 * @date        2023-08-26
 * @brief       AP3216C驱动代码
 ****************************************************************************************************
 */

#define __IIC_VERSION__  "1.0"

#include "ap3216c.h"

i2c_obj_t ap3216c_master;

static esp_err_t ap3216c_read_one_byte(uint8_t* data, uint8_t reg)
{
    uint8_t reg_buf[1];

    reg_buf[0] = reg;

    i2c_buf_t buf[2] = {
        {.len = 1, .buf = reg_buf},
        {.len = 1, .buf = data},
    };

    i2c_transfer(&ap3216c_master, AP3216C_ADDR, 2, buf, I2C_FLAG_WRITE | I2C_FLAG_READ | I2C_FLAG_STOP);
    return ESP_OK;
}

static esp_err_t ap3216c_write_one_byte(uint8_t reg, uint8_t data)
{
    uint8_t reg_buf[1];

    reg_buf[0] = reg;
    
    i2c_buf_t buf[2] = {
        {.len = 1, .buf = reg_buf},
        {.len = 1, .buf = &data},
    };

    i2c_transfer(&ap3216c_master, AP3216C_ADDR, 2, buf, I2C_FLAG_STOP);
    return ESP_OK;
}

uint8_t ap3216c_comfig(void)
{
    uint8_t temp;
    
    ap3216c_write_one_byte(0x00, 0X04);
    vTaskDelay(50);
    ap3216c_write_one_byte(0x00, 0X03);
    ap3216c_read_one_byte(&temp,0X00);

    if (temp == 0X03)
    {
        ESP_LOGI("AP3216C", "AP3216C Success!!!");
        return 0;
    }
    else
    {
        ESP_LOGE("AP3216C", "AP3216C Fail!!!");
        return 1;
    }
} 

void ap3216c_read_data(uint16_t *ir, uint16_t *ps, uint16_t *als)
{
    uint8_t buf[6] = {0};
    uint8_t i;

    for (i = 0; i < 6; i++)
    {
        ap3216c_read_one_byte(&buf[i],0X0A + i);
    }

    if (buf[0] & 0X80)
    {
        *ir = 0;
    }
    else 
    {
        *ir = ((uint16_t)buf[1] << 2) | (buf[0] & 0X03);
    }

    *als = ((uint16_t)buf[3] << 8) | buf[2];

    if (buf[4] & 0x40) 
    {
        *ps = 0;
    }
    else
    {
        *ps = ((uint16_t)(buf[5] & 0X3F) << 4) | (buf[4] & 0X0F);
    }
}

void ap3216c_init(i2c_obj_t self)
{
    if (self.init_flag == ESP_FAIL)
    {
        iic_init(I2C_NUM_0);
    }

    ap3216c_master = self;

    while (ap3216c_comfig())
    {
        ESP_LOGE("AP3216C", "AP3216C init Fail!!!");
        vTaskDelay(500);
    }
}

