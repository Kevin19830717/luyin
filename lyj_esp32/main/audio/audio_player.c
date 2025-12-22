#include "audio_player.h"
#include "driver/i2s.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include <string.h>
#include <stdlib.h>
#include "mp3dec.h"
#include "es8388_driver.h"
#include "i2s_manager.h"

static SemaphoreHandle_t s_mutex = NULL;
static volatile bool s_playing = false;
static HMP3Decoder s_decoder = NULL;

typedef struct { const uint8_t *data; size_t size; } mp3_pkt_t;

static void play_task(void *arg) {
    mp3_pkt_t *pkt = (mp3_pkt_t *)arg;
    unsigned char *read_ptr = (unsigned char *)pkt->data;
    int bytes_left = (int)pkt->size;
    int16_t pcm[1152 * 2];
    MP3FrameInfo info;
    
    while (s_playing && bytes_left > 0) {
        int offset = MP3FindSyncWord(read_ptr, bytes_left);
        if (offset < 0) break;
        
        read_ptr += offset;
        bytes_left -= offset;
        
        int res = MP3Decode(s_decoder, &read_ptr, &bytes_left, pcm, 0);
        if (res != 0) {
            continue;
        }
        
        MP3GetLastFrameInfo(s_decoder, &info);
        
        // Ensure I2S clock matches sample rate
        i2s_set_clk(I2S_NUM_0, info.samprate, I2S_BITS_PER_SAMPLE_16BIT,
                    info.nChans == 2 ? I2S_CHANNEL_STEREO : I2S_CHANNEL_MONO);
                    
        size_t written = 0;
        i2s_write(I2S_NUM_0, pcm, info.outputSamps * sizeof(int16_t), &written, portMAX_DELAY);
    }
    
    s_playing = false;
    free((void *)pkt->data);
    free(pkt);
    vTaskDelete(NULL);
}

esp_err_t audio_player_init(void) {
    s_mutex = xSemaphoreCreateMutex();
    if (!s_mutex) return ESP_FAIL;
    
    // Use i2s_manager for initialization
    esp_err_t ret = i2s_manager_init();
    if (ret != ESP_OK) return ret;
    
    es8388_init_playback();
    
    s_decoder = MP3InitDecoder();
    if (!s_decoder) return ESP_FAIL;
    
    return ESP_OK;
}

void audio_player_play_mp3(const uint8_t *data, size_t size) {
    xSemaphoreTake(s_mutex, portMAX_DELAY);
    s_playing = true;
    
    uint8_t *copy = (uint8_t *)malloc(size);
    if (copy) memcpy(copy, data, size);
    
    mp3_pkt_t *pkt = (mp3_pkt_t *)malloc(sizeof(mp3_pkt_t));
    if (pkt) { pkt->data = copy; pkt->size = size; }
    
    xTaskCreate(play_task, "play_task", 8192, (void *)pkt, 5, NULL);
    xSemaphoreGive(s_mutex);
}

void audio_player_stop(void) {
    s_playing = false;
}

bool audio_player_is_playing(void) { return s_playing; }

void audio_player_deinit(void) {
    audio_player_stop();
    // Do not uninstall I2S driver as it is managed by i2s_manager and shared with recorder
    // i2s_driver_uninstall(I2S_NUM_0);
    if (s_decoder) { MP3FreeDecoder(s_decoder); s_decoder = NULL; }
    if (s_mutex) vSemaphoreDelete(s_mutex);
}
