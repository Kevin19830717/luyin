#include "audio_recorder.h"
#include "es8388_driver.h"
#include "driver/i2s.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "i2s_manager.h"
#include <string.h>
#include <stdlib.h>

static TaskHandle_t s_rec_task = NULL;
static SemaphoreHandle_t s_mutex = NULL;
static uint8_t *s_buf = NULL;
static size_t s_size = 0;
static volatile bool s_running = false;

static void rec_task(void *arg) {
    uint8_t tmp[1024];
    while (s_running) {
        size_t bytes_read = 0;
        i2s_read(I2S_NUM_0, tmp, sizeof(tmp), &bytes_read, portMAX_DELAY);
        if (bytes_read > 0) {
            xSemaphoreTake(s_mutex, portMAX_DELAY);
            uint8_t *newbuf = (uint8_t *)realloc(s_buf, s_size + bytes_read);
            if (newbuf) {
                s_buf = newbuf;
                memcpy(s_buf + s_size, tmp, bytes_read);
                s_size += bytes_read;
            }
            xSemaphoreGive(s_mutex);
        }
    }
    vTaskDelete(NULL);
}

esp_err_t audio_recorder_init(void) {
    s_mutex = xSemaphoreCreateMutex();
    if (!s_mutex) return ESP_FAIL;

    // Use i2s_manager for initialization
    esp_err_t ret = i2s_manager_init();
    if (ret != ESP_OK) return ret;

    es8388_init_record();
    return ESP_OK;
}

void audio_recorder_start(void) {
    xSemaphoreTake(s_mutex, portMAX_DELAY);
    if (s_buf) { free(s_buf); s_buf = NULL; s_size = 0; }
    xSemaphoreGive(s_mutex);

    s_running = true;
    xTaskCreate(rec_task, "rec_task", 8192, NULL, 5, &s_rec_task);
}

void audio_recorder_stop(void) {
    s_running = false;
    vTaskDelay(pdMS_TO_TICKS(50));
}

uint8_t *audio_recorder_get_data(size_t *audio_size) {
    xSemaphoreTake(s_mutex, portMAX_DELAY);
    uint8_t *out = NULL;
    if (s_size > 0) {
        out = (uint8_t *)malloc(s_size);
        if (out) memcpy(out, s_buf, s_size);
    }
    if (audio_size) *audio_size = s_size;
    if (s_buf) { free(s_buf); s_buf = NULL; s_size = 0; }
    xSemaphoreGive(s_mutex);
    return out;
}
