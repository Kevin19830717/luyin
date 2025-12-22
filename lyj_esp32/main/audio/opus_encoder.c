#include "opus_encoder.h"
#include <stdlib.h>
#include <string.h>
#include "opus.h"

static int s_sr = 16000;
static int s_ch = 1;
static OpusEncoder *s_enc = NULL;

esp_err_t my_opus_encoder_init(int sr, int ch) {
    s_sr = sr;
    s_ch = ch;
    int err = 0;
    if (s_enc) {
        opus_encoder_destroy(s_enc);
        s_enc = NULL;
    }
    s_enc = opus_encoder_create(sr, ch, OPUS_APPLICATION_VOIP, &err);
    if (err != OPUS_OK || !s_enc) return ESP_FAIL;
    opus_encoder_ctl(s_enc, OPUS_SET_BITRATE(32000));
    opus_encoder_ctl(s_enc, OPUS_SET_COMPLEXITY(1));
    opus_encoder_ctl(s_enc, OPUS_SET_VBR(1));
    opus_encoder_ctl(s_enc, OPUS_SET_DTX(0));
    return ESP_OK;
}

uint8_t *opus_encode_audio(const uint8_t *pcm_data, size_t pcm_size, int sr, int ch, size_t *encoded_size) {
    if (!s_enc || sr != s_sr || ch != s_ch) return NULL;
    int frame_ms = 20;
    int frame_samples = (sr * frame_ms) / 1000;
    int bytes_per_sample = 2;
    size_t total_frames = pcm_size / (frame_samples * bytes_per_sample);
    size_t max_packet_bytes = 1275;
    size_t out_cap = total_frames * (max_packet_bytes + 2);
    uint8_t *out = (uint8_t *)malloc(out_cap);
    if (!out) return NULL;
    size_t out_off = 0;
    const opus_int16 *samples = (const opus_int16 *)pcm_data;
    for (size_t i = 0; i < total_frames; ++i) {
        const opus_int16 *frame = samples + i * frame_samples;
        uint8_t packet[1275];
        int ret = opus_encode(s_enc, frame, frame_samples, packet, (opus_int32)max_packet_bytes);
        if (ret <= 0) { free(out); return NULL; }
        out[out_off++] = (uint8_t)((ret >> 8) & 0xFF);
        out[out_off++] = (uint8_t)(ret & 0xFF);
        memcpy(out + out_off, packet, ret);
        out_off += ret;
    }
    *encoded_size = out_off;
    return out;
}

esp_err_t opus_encode_stream(const uint8_t *pcm_data, size_t pcm_size, int sr, int ch, int frame_ms,
                             void (*on_packet)(const uint8_t *packet, size_t packet_size, void *user), void *user) {
    if (!s_enc || sr != s_sr || ch != s_ch || !on_packet) return ESP_FAIL;
    int frame_samples = (sr * frame_ms) / 1000;
    int bytes_per_sample = 2;
    size_t total_frames = pcm_size / (frame_samples * bytes_per_sample);
    const opus_int16 *samples = (const opus_int16 *)pcm_data;
    for (size_t i = 0; i < total_frames; ++i) {
        const opus_int16 *frame = samples + i * frame_samples;
        uint8_t packet[1275];
        int ret = opus_encode(s_enc, frame, frame_samples, packet, 1275);
        if (ret <= 0) return ESP_FAIL;
        on_packet(packet, (size_t)ret, user);
    }
    return ESP_OK;
}

void opus_encoder_deinit(void) {
    if (s_enc) {
        opus_encoder_destroy(s_enc);
        s_enc = NULL;
    }
}
