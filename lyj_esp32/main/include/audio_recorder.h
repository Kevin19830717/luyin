#pragma once
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"
esp_err_t audio_recorder_init(void);
void audio_recorder_start(void);
void audio_recorder_stop(void);
uint8_t *audio_recorder_get_data(size_t *audio_size);
