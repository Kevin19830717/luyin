/**
 ****************************************************************************************************
 * @file        main.c
 * @author      Audio Serial Transfer
 * @version     V1.0
 * @date        2024-12-20
 * @brief       ESP32-S3 音频串口传输
 *              - 录音模式：麦克风 → 串口 → 电脑存储
 *              - 播放模式：电脑 → 串口 → 喇叭播放
 ****************************************************************************************************
 */

#include "nvs_flash.h"
#include "iic.h"
#include "xl9555.h"
#include "led.h"
#include "key.h"
#include "es8388.h"
#include "i2s.h"
#include "uart_audio.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "wifi_manager.h"
#include "tcp_client.h"

static const char *TAG = "MAIN";

i2c_obj_t i2c0_master;

static volatile bool s_tts_playing = false;
static volatile TickType_t s_tts_last_chunk_ticks = 0;

static void on_ai_text_received(const char *text, uint32_t file_id, double timestamp);
static void on_tts_audio_received(const uint8_t *data, size_t size);
static void tts_monitor_task(void *arg);

/**
 * @brief       按键处理任务
 * @note        KEY0: 开始/停止录音 (XL9555 IO扩展)
 *              BOOT: 备用控制
 */
static void key_task(void *arg)
{
    uint8_t key;
    
    while (1) {
        key = xl9555_key_scan(0);
        switch (key) {
            case KEY0_PRES: {
                audio_mode_t mode = uart_audio_get_mode();
                if (mode == MODE_IDLE) {
                    uart_audio_start_record();
                    LED(1);
                    ESP_LOGI(TAG, "按键触发: 开始录音");
                } else if (mode == MODE_RECORDING) {
                    uart_audio_stop_record();
                    LED(0);
                    ESP_LOGI(TAG, "按键触发: 停止录音");
                    const uint8_t *pcm_buf = NULL;
                    size_t pcm_len = 0;
                    if (uart_audio_get_record_data(&pcm_buf, &pcm_len)) {
                        esp_err_t send_ret = tcp_send_wav_pcm(pcm_buf, pcm_len, AUDIO_SAMPLE_RATE, AUDIO_CHANNELS);
                        if (send_ret == ESP_OK) {
                            ESP_LOGI(TAG, "已发送录音到后端, 大小: %d 字节", (int)pcm_len);
                        } else {
                            ESP_LOGE(TAG, "发送录音到后端失败: %d (大小: %d 字节)", (int)send_ret, (int)pcm_len);
                        }
                    } else {
                        ESP_LOGW(TAG, "没有可发送的录音数据");
                    }
                } else if (mode == MODE_PLAYING) {
                    uart_audio_stop();
                    LED(0);
                    ESP_LOGI(TAG, "按键触发: 停止播放");
                }
                break;
            }

            case KEY1_PRES:
                uart_audio_stop_record();
                LED(0);
                ESP_LOGI(TAG, "按键触发: 返回空闲");
                break;
        }
        
        vTaskDelay(pdMS_TO_TICKS(50));
    }
}

/**
 * @brief       LED状态指示任务
 */
static void led_status_task(void *arg)
{
    while (1) {
        audio_mode_t mode = uart_audio_get_mode();
        
        switch (mode) {
            case MODE_IDLE:
                /* 空闲: LED灭 */
                LED(0);
                vTaskDelay(pdMS_TO_TICKS(500));
                break;
                
            case MODE_RECORDING:
                /* 录音: LED常亮 */
                LED(1);
                vTaskDelay(pdMS_TO_TICKS(100));
                break;
                
            case MODE_PLAYING:
                /* 播放: LED闪烁 */
                LED_TOGGLE();
                vTaskDelay(pdMS_TO_TICKS(200));
                break;
        }
    }
}

static void on_ai_text_received(const char *text, uint32_t file_id, double timestamp)
{
    if (!text) {
        return;
    }
    ESP_LOGI(TAG, "AI 文本响应: file_id=%" PRIu32 ", time=%f, text=%s",
             file_id, timestamp, text);
}

static void on_tts_audio_received(const uint8_t *data, size_t size)
{
    if (!data || size == 0) {
        return;
    }
    if (!s_tts_playing) {
        uart_audio_start_network_mp3();
        s_tts_playing = true;
    }
    uart_audio_feed_network_mp3(data, size);
    s_tts_last_chunk_ticks = xTaskGetTickCount();
}

static void tts_monitor_task(void *arg)
{
    const TickType_t interval = pdMS_TO_TICKS(500);
    const TickType_t timeout = pdMS_TO_TICKS(2000);
    while (1) {
        if (s_tts_playing) {
            TickType_t now = xTaskGetTickCount();
            if (now - s_tts_last_chunk_ticks > timeout) {
                uart_audio_stop_network_mp3();
                s_tts_playing = false;
            }
        }
        vTaskDelay(interval);
    }
}

void app_main(void)
{
    esp_err_t ret;

    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "   ESP32-S3 音频串口传输系统 (lgh2)");
    ESP_LOGI(TAG, "   采样率: 16kHz, 16bit, 单声道");
    ESP_LOGI(TAG, "========================================");

    ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    wifi_init_sta("REDMI K90", "19830717");
    ESP_LOGI(TAG, "WiFi 初始化已启动，等待连接...");
    for (int i = 0; i < 50; i++) {
        if (wifi_is_connected()) {
            ESP_LOGI(TAG, "WiFi 已连接");
            break;
        }
        vTaskDelay(pdMS_TO_TICKS(200));
    }

    tcp_client_init("172.31.202.250", 8888);
    tcp_register_callbacks(on_ai_text_received, on_tts_audio_received);
    tcp_send_device_register("lgh2_s3", "v1.0");

    i2c0_master = iic_init(I2C_NUM_0);
    ESP_LOGI(TAG, "I2C 初始化完成");

    led_init();
    LED(0);
    ESP_LOGI(TAG, "LED 初始化完成");

    key_init();
    ESP_LOGI(TAG, "KEY 初始化完成");

    xl9555_init(i2c0_master);
    ESP_LOGI(TAG, "XL9555 初始化完成");

    es8388_init(i2c0_master);
    ESP_LOGI(TAG, "ES8388 初始化完成");

    ret = i2s_init();
    if (ret == ESP_OK) {
        ESP_LOGI(TAG, "I2S 初始化完成");
    } else {
        ESP_LOGE(TAG, "I2S 初始化失败: %d", ret);
    }

    ret = uart_audio_init(UART_NUM_1, 17, 18);
    if (ret == ESP_OK) {
        ESP_LOGI(TAG, "UART音频模块初始化完成");
    } else {
        ESP_LOGE(TAG, "UART音频模块初始化失败: %d", ret);
    }

    uart_audio_start();
    ESP_LOGI(TAG, "音频处理任务已启动");

    xTaskCreate(key_task, "key_task", 2048, NULL, 5, NULL);
    xTaskCreate(led_status_task, "led_status", 2048, NULL, 3, NULL);
    xTaskCreate(tts_monitor_task, "tts_monitor", 2048, NULL, 4, NULL);

    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "   系统启动完成!");
    ESP_LOGI(TAG, "   KEY0: 录音并发送到后端");
    ESP_LOGI(TAG, "   KEY1: 返回空闲模式");
    ESP_LOGI(TAG, "   音频串口: UART1 (TX=17, RX=18)");
    ESP_LOGI(TAG, "   日志串口: UART0 (USB)");
    ESP_LOGI(TAG, "========================================");
}
