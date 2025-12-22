#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "driver/gpio.h"
#include "esp_log.h"
#include "nvs_flash.h"
#include "esp_spiffs.h"
#include <sys/unistd.h>
#include <sys/stat.h>
#include "wifi_manager.h"
#include "tcp_client.h"
#include "audio_recorder.h"
#include "audio_player.h"
#include "opus_encoder.h"
#include "sdkconfig.h"

// Default Configuration if not defined in sdkconfig
#ifndef CONFIG_BUTTON_ACTIVE_LEVEL
#define CONFIG_BUTTON_ACTIVE_LEVEL 0
#endif

#ifndef CONFIG_LED_GPIO
#define CONFIG_LED_GPIO 1
#endif

#ifndef CONFIG_LED_ACTIVE_LEVEL
#define CONFIG_LED_ACTIVE_LEVEL 1
#endif

#ifndef CONFIG_BUTTON_GPIO_0
#define CONFIG_BUTTON_GPIO_0 0
#endif

#ifndef CONFIG_BUTTON_GPIO_1
#define CONFIG_BUTTON_GPIO_1 -1
#endif

#ifndef CONFIG_BUTTON_GPIO_2
#define CONFIG_BUTTON_GPIO_2 -1
#endif

#ifndef CONFIG_BUTTON_GPIO_3
#define CONFIG_BUTTON_GPIO_3 -1
#endif

// Force Button to GPIO 0 (BOOT)
// #define RECORD_BUTTON_GPIO GPIO_NUM_0 // Removed hardcoding
#define LED_GPIO ((gpio_num_t)CONFIG_LED_GPIO)

// Note: To support multiple buttons (key0123), you need to define their GPIOs and add logic in button_task.
// If key0123 are on an IO Expander (like XL9555), you need an I2C driver for it.
// Current code only supports the BOOT button (GPIO 0).

typedef enum {
    STATE_IDLE = 0,
    STATE_RECORDING,
    STATE_PROCESSING,
    STATE_PLAYING
} system_state_t;

static const char *TAG = "AI_AUDIO_ASSISTANT";
static volatile system_state_t current_state = STATE_IDLE;
static SemaphoreHandle_t state_mutex = NULL;

static esp_err_t init_spiffs(void) {
    ESP_LOGI(TAG, "Initializing SPIFFS");
    esp_vfs_spiffs_conf_t conf = {
      .base_path = "/spiffs",
      .partition_label = NULL,
      .max_files = 5,
      .format_if_mount_failed = true
    };
    esp_err_t ret = esp_vfs_spiffs_register(&conf);
    if (ret != ESP_OK) {
        if (ret == ESP_FAIL) ESP_LOGE(TAG, "Failed to mount or format filesystem");
        else if (ret == ESP_ERR_NOT_FOUND) ESP_LOGE(TAG, "Failed to find SPIFFS partition");
        else ESP_LOGE(TAG, "Failed to initialize SPIFFS (%s)", esp_err_to_name(ret));
        return ret;
    }
    size_t total = 0, used = 0;
    ret = esp_spiffs_info(NULL, &total, &used);
    if (ret != ESP_OK) ESP_LOGE(TAG, "Failed to get SPIFFS partition information (%s)", esp_err_to_name(ret));
    else ESP_LOGI(TAG, "Partition size: total: %zu, used: %zu", total, used);
    return ESP_OK;
}

static void write_wav_file(const char *path, uint8_t *data, size_t len, int sample_rate, int channels) {
    ESP_LOGI(TAG, "Writing WAV file to %s, size: %zu", path, len);
    FILE *f = fopen(path, "wb");
    if (f == NULL) {
        ESP_LOGE(TAG, "Failed to open file for writing");
        return;
    }
    int bits_per_sample = 16;
    int byte_rate = sample_rate * channels * bits_per_sample / 8;
    int block_align = channels * bits_per_sample / 8;
    int data_chunk_size = len;
    int chunk_size = 36 + data_chunk_size;
    
    // WAV Header
    fwrite("RIFF", 1, 4, f);
    fwrite(&chunk_size, 4, 1, f);
    fwrite("WAVE", 1, 4, f);
    fwrite("fmt ", 1, 4, f);
    int subchunk1_size = 16;
    fwrite(&subchunk1_size, 4, 1, f);
    short audio_format = 1; // PCM
    fwrite(&audio_format, 2, 1, f);
    short num_channels = channels;
    fwrite(&num_channels, 2, 1, f);
    fwrite(&sample_rate, 4, 1, f);
    fwrite(&byte_rate, 4, 1, f);
    short block_align_s = block_align;
    fwrite(&block_align_s, 2, 1, f);
    short bits_per_sample_s = bits_per_sample;
    fwrite(&bits_per_sample_s, 2, 1, f);
    fwrite("data", 1, 4, f);
    fwrite(&data_chunk_size, 4, 1, f);
    
    // Data
    fwrite(data, 1, len, f);
    fclose(f);
    ESP_LOGI(TAG, "WAV file written successfully");
}

static void button_task(void *arg) {
    int buttons[] = {
        CONFIG_BUTTON_GPIO_0, 
        CONFIG_BUTTON_GPIO_1, 
        CONFIG_BUTTON_GPIO_2, 
        CONFIG_BUTTON_GPIO_3
    };
    int num_buttons = sizeof(buttons) / sizeof(buttons[0]);
    
    for (int i = 0; i < num_buttons; i++) {
        if (buttons[i] >= 0) {
            ESP_LOGI(TAG, "Monitoring Button %d on GPIO %d", i, buttons[i]);
            gpio_config_t io_conf = {
                .pin_bit_mask = (1ULL << buttons[i]),
                .mode = GPIO_MODE_INPUT,
                .pull_up_en = CONFIG_BUTTON_ACTIVE_LEVEL == 0,
                .pull_down_en = CONFIG_BUTTON_ACTIVE_LEVEL == 1,
                .intr_type = GPIO_INTR_DISABLE,
            };
            gpio_config(&io_conf);
        }
    }

    // bool last_state = true; 
    // if (CONFIG_BUTTON_ACTIVE_LEVEL == 1) last_state = false;
    
    bool is_pressing = false;
    int active_button = -1;
    
    while (1) {
        bool any_pressed = false;
        int current_pressed_btn = -1;

        for (int i = 0; i < num_buttons; i++) {
            if (buttons[i] < 0) continue;
            
            if (gpio_get_level(buttons[i]) == CONFIG_BUTTON_ACTIVE_LEVEL) {
                any_pressed = true;
                current_pressed_btn = i;
                break; // Handle one button at a time
            }
        }
        
        // Check for press
        if (any_pressed) {
            if (!is_pressing) {
                // Debounce
                vTaskDelay(pdMS_TO_TICKS(20));
                if (gpio_get_level(buttons[current_pressed_btn]) == CONFIG_BUTTON_ACTIVE_LEVEL) {
                    is_pressing = true;
                    active_button = current_pressed_btn;
                    ESP_LOGI(TAG, "Button %d Pressed", active_button);
                    
                    xSemaphoreTake(state_mutex, portMAX_DELAY);
                    if (current_state == STATE_IDLE) {
                        current_state = STATE_RECORDING;
                        audio_recorder_start();
                        gpio_set_level(LED_GPIO, CONFIG_LED_ACTIVE_LEVEL); // LED ON
                    }
                    xSemaphoreGive(state_mutex);
                }
            }
        } else {
            // Check for release
            if (is_pressing) {
                // Debounce
                vTaskDelay(pdMS_TO_TICKS(20));
                // Verify the active button is released
                if (active_button >= 0 && gpio_get_level(buttons[active_button]) != CONFIG_BUTTON_ACTIVE_LEVEL) {
                    is_pressing = false;
                    ESP_LOGI(TAG, "Button %d Released", active_button);
                    active_button = -1;
                    
                    xSemaphoreTake(state_mutex, portMAX_DELAY);
                    if (current_state == STATE_RECORDING) {
                        current_state = STATE_PROCESSING;
                        audio_recorder_stop();
                        gpio_set_level(LED_GPIO, 1 - CONFIG_LED_ACTIVE_LEVEL); // LED OFF (will blink in task)
                        
                        size_t audio_size = 0;
                        uint8_t *audio_data = audio_recorder_get_data(&audio_size);
                        if (audio_data && audio_size > 0) {
                            // Save local WAV file
                            static int record_index = 0;
                            char filename[64];
                            // Use subdirectory simulation
                            snprintf(filename, sizeof(filename), "/spiffs/rec_%d.wav", record_index++ % 5);
                            write_wav_file(filename, audio_data, audio_size, 16000, 1);
                            
                            size_t encoded_size = 0;
                            uint8_t *encoded_data = opus_encode_audio(audio_data, audio_size, 16000, 1, &encoded_size);
                            if (encoded_data) {
                                tcp_send_audio_data(encoded_data, encoded_size, 16000, 1, "opus");
                                free(encoded_data);
                            }
                            free(audio_data);
                        } else {
                            ESP_LOGW(TAG, "No audio data recorded");
                            current_state = STATE_IDLE; // Go back to idle if no data
                        }
                    }
                    xSemaphoreGive(state_mutex);
                }
            }
        }
        
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}

static void led_task(void *arg) {
    ESP_LOGI(TAG, "LED task started, monitoring GPIO %d", LED_GPIO);
    gpio_config_t led_conf = {
        .pin_bit_mask = (1ULL << LED_GPIO),
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = 0,
        .pull_down_en = 0,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&led_conf);
    gpio_set_level(LED_GPIO, 1 - CONFIG_LED_ACTIVE_LEVEL);
    
    while (1) {
        xSemaphoreTake(state_mutex, portMAX_DELAY);
        system_state_t s = current_state;
        xSemaphoreGive(state_mutex);
        
        switch (s) {
            case STATE_IDLE:
                // Heartbeat blink every 2 seconds
                gpio_set_level(LED_GPIO, CONFIG_LED_ACTIVE_LEVEL);
                vTaskDelay(pdMS_TO_TICKS(50));
                gpio_set_level(LED_GPIO, 1 - CONFIG_LED_ACTIVE_LEVEL);
                vTaskDelay(pdMS_TO_TICKS(1950));
                break;
            case STATE_RECORDING:
                // Solid ON
                gpio_set_level(LED_GPIO, CONFIG_LED_ACTIVE_LEVEL);
                vTaskDelay(pdMS_TO_TICKS(100));
                break;
            case STATE_PROCESSING:
                // Fast blink
                gpio_set_level(LED_GPIO, CONFIG_LED_ACTIVE_LEVEL);
                vTaskDelay(pdMS_TO_TICKS(100));
                gpio_set_level(LED_GPIO, 1 - CONFIG_LED_ACTIVE_LEVEL);
                vTaskDelay(pdMS_TO_TICKS(100));
                break;
            case STATE_PLAYING:
                // Double blink
                gpio_set_level(LED_GPIO, CONFIG_LED_ACTIVE_LEVEL);
                vTaskDelay(pdMS_TO_TICKS(50));
                gpio_set_level(LED_GPIO, 1 - CONFIG_LED_ACTIVE_LEVEL);
                vTaskDelay(pdMS_TO_TICKS(50));
                gpio_set_level(LED_GPIO, CONFIG_LED_ACTIVE_LEVEL);
                vTaskDelay(pdMS_TO_TICKS(50));
                gpio_set_level(LED_GPIO, 1 - CONFIG_LED_ACTIVE_LEVEL);
                vTaskDelay(pdMS_TO_TICKS(850));
                break;
        }
    }
}

static void on_ai_text_received(const char *text, uint32_t file_id, double timestamp) {
    ESP_LOGI(TAG, "Received AI Text: %s", text);
}

static void on_audio_data_received(const uint8_t *data, size_t size) {
    ESP_LOGI(TAG, "Received Audio Data: %zu bytes", size);
    xSemaphoreTake(state_mutex, portMAX_DELAY);
    current_state = STATE_PLAYING;
    xSemaphoreGive(state_mutex);
    
    audio_player_play_mp3(data, size);
    
    // Simple hack: Wait a bit or just set IDLE and let the player task finish.
    vTaskDelay(pdMS_TO_TICKS(100)); 
    xSemaphoreTake(state_mutex, portMAX_DELAY);
    current_state = STATE_IDLE;
    xSemaphoreGive(state_mutex);
}

static void heartbeat_task(void *arg) {
    while (1) {
        vTaskDelay(pdMS_TO_TICKS(10000)); // 10 seconds interval
        tcp_send_heartbeat();
    }
}

void app_main(void) {
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        nvs_flash_erase();
        ret = nvs_flash_init();
    }
    
    init_spiffs(); // Initialize SPIFFS
    
    state_mutex = xSemaphoreCreateMutex();
    
    wifi_init_sta("vivo S16", "19830717");
    while (!wifi_is_connected()) vTaskDelay(pdMS_TO_TICKS(100));
    
    audio_recorder_init();
    audio_player_init();
    my_opus_encoder_init(16000, 1);
    
    tcp_client_init("192.168.168.250", 8888);
    tcp_register_callbacks(on_ai_text_received, on_audio_data_received);
    
    xTaskCreate(button_task, "button_task", 12288, NULL, 5, NULL);
    xTaskCreate(led_task, "led_task", 4096, NULL, 5, NULL);
    xTaskCreate(heartbeat_task, "heartbeat_task", 4096, NULL, 3, NULL);
    
    while (1) vTaskDelay(pdMS_TO_TICKS(1000));
}
