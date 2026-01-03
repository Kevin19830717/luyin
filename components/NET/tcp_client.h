#pragma once
#include <stdint.h>
#include <stddef.h>
#include "esp_err.h"

typedef void (*ai_text_callback_t)(const char *text, uint32_t file_id, double timestamp);
typedef void (*audio_data_callback_t)(const uint8_t *data, size_t size);

void tcp_client_init(const char *server_ip, int port);
void tcp_register_callbacks(ai_text_callback_t text_cb, audio_data_callback_t audio_cb);
void tcp_send_device_register(const char *device_id, const char *version);
esp_err_t tcp_send_wav_pcm(const uint8_t *pcm, size_t pcm_size, uint32_t sample_rate, uint32_t channels);
void tcp_send_heartbeat(void);

