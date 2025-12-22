#pragma once
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#include "esp_err.h"
esp_err_t audio_player_init(void);
void audio_player_play_mp3(const uint8_t *data, size_t size);
void audio_player_stop(void);
bool audio_player_is_playing(void);
void audio_player_deinit(void);
