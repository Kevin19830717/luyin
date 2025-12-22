#pragma once
#include <stdint.h>
#include <stdbool.h>
typedef enum {
    STATE_IDLE = 0,
    STATE_RECORDING,
    STATE_PROCESSING,
    STATE_PLAYING
} system_state_t;
void ai_audio_assistant_init(void);
void start_recording(void);
void stop_recording_and_send(void);
system_state_t get_current_state(void);
typedef void (*ai_text_callback_t)(const char *text, uint32_t file_id, double timestamp);
typedef void (*audio_data_callback_t)(const uint8_t *data, size_t size);
void register_ai_text_callback(ai_text_callback_t callback);
void register_audio_data_callback(audio_data_callback_t callback);
