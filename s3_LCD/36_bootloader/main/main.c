#include "nvs_flash.h"
#include "iic.h"
#include "xl9555.h"
#include "lvgl_demo.h"
#include "spi.h"
#include "key.h"
#include "led.h"
#include "24cxx.h"
#include "manage.h"
#include "app_test.h"
#include "adc1.h"
#include "qma6100p.h"
#include "es8388.h"
#include "i2s.h"
#include "exfuns.h"
#include "esp_rtc.h"
#include "lcd.h"

/* 必须包含 LVGL 头文件 */
#include "lvgl.h"

i2c_obj_t i2c0_master;

/* 1. 声明我们在 lvgl_demo.c 底部新加的函数 */
extern void app_new_test_start(void);
/* 声明外部函数 (加上这一行！) */
extern void app_serial_demo(void);
/**
 * @brief       程序入口
 */
void app_main(void)
{
    esp_err_t ret;

    ret = nvs_flash_init(); /* 初始化NVS */

    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND)
    {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }

    i2c0_master = iic_init(I2C_NUM_0);      /* 初始化IIC0 */
    spi2_init();                            /* 初始化SPI */
    led_init();                             /* 初始化LED */
    key_init();                             /* 初始化KEY */
    xl9555_init(i2c0_master);               /* IO扩展芯片初始化 */
    at24cxx_init(i2c0_master);              /* 初始化24CXX */
    ap3216c_init(i2c0_master);              /* 初始化AP3216C */
    qma6100p_init(i2c0_master);             /* 初始化三轴加速度计 */
    es8388_init(i2c0_master);               /* ES8388初始化 */
    rtc_set_time(2023, 12, 26, 11, 32, 00); /* 设置RTC时间 */
    lcd_init();                             /* LCD屏初始化 */
    lcd_clear(WHITE);                       /* 清屏为白色 */

    /* 🔴 SD卡相关的一定要注释掉，防止卡死 */
    // exfuns_init();
    // func_test();

    // ---------------------------------------------------------
    // 🔴 这里的调用改为新的 3500字库动态演示函数
    // ---------------------------------------------------------
    // app_new_test_start();     /* 动态显示 */
    app_serial_demo(); /* 串口中文显示 */
}