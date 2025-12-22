#pragma once
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"
esp_err_t my_opus_encoder_init(int sr, int ch);
uint8_t *opus_encode_audio(const uint8_t *pcm_data, size_t pcm_size, int sr, int ch, size_t *encoded_size);
void opus_encoder_deinit(void);
esp_err_t opus_encode_stream(const uint8_t *pcm_data, size_t pcm_size, int sr, int ch, int frame_ms,
                             void (*on_packet)(const uint8_t *packet, size_t packet_size, void *user), void *user);
