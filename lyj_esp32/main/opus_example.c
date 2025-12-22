#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "opus.h"

#define SAMPLE_RATE 16000
#define CHANNELS 1
#define FRAME_SIZE_MS 20
#define FRAME_SIZE (SAMPLE_RATE * FRAME_SIZE_MS / 1000)
#define MAX_PACKET_SIZE 1500

static OpusEncoder *encoder = NULL;
static OpusDecoder *decoder = NULL;

/**
 * 生成模拟的PCM音频数据（正弦波）
 */
void generate_sine_wave(int16_t *buffer, int frame_size, int frequency, int sample_rate, float amplitude) {
    static float phase = 0.0;
    float phase_increment = 2.0 * M_PI * frequency / sample_rate;
    
    for (int i = 0; i < frame_size; i++) {
        buffer[i] = (int16_t)(amplitude * sin(phase) * 32767);
        phase += phase_increment;
        if (phase >= 2.0 * M_PI) {
            phase -= 2.0 * M_PI;
        }
    }
}

/**
 * 初始化Opus编码器
 */
int init_opus_encoder() {
    int error;
    encoder = opus_encoder_create(SAMPLE_RATE, CHANNELS, OPUS_APPLICATION_VOIP, &error);
    if (error != OPUS_OK) {
        printf("Cannot create encoder: %s\n", opus_strerror(error));
        return -1;
    }
    
    // 设置编码参数
    opus_encoder_ctl(encoder, OPUS_SET_BITRATE(24000));
    opus_encoder_ctl(encoder, OPUS_SET_COMPLEXITY(5));
    opus_encoder_ctl(encoder, OPUS_SET_SIGNAL(OPUS_SIGNAL_VOICE));
    
    printf("Opus encoder initialized\n");
    return 0;
}

/**
 * 初始化Opus解码器
 */
int init_opus_decoder() {
    int error;
    decoder = opus_decoder_create(SAMPLE_RATE, CHANNELS, &error);
    if (error != OPUS_OK) {
        printf("Cannot create decoder: %s\n", opus_strerror(error));
        return -1;
    }
    
    printf("Opus decoder initialized\n");
    return 0;
}

/**
 * 编码PCM数据为Opus格式
 */
int encode_pcm_frame(int16_t *pcm_buffer, unsigned char *opus_buffer, int frame_size) {
    int len = opus_encode(encoder, pcm_buffer, frame_size, opus_buffer, MAX_PACKET_SIZE);
    if (len < 0) {
        printf("Encode error: %s\n", opus_strerror(len));
        return -1;
    }
    
    printf("Encoded frame: %d bytes\n", len);
    return len;
}

/**
 * 解码Opus数据为PCM格式
 */
int decode_opus_frame(unsigned char *opus_buffer, int opus_len, int16_t *pcm_buffer, int frame_size) {
    int samples = opus_decode(decoder, opus_buffer, opus_len, pcm_buffer, frame_size, 0);
    if (samples < 0) {
        printf("Decode error: %s\n", opus_strerror(samples));
        return -1;
    }
    
    printf("Decoded frame: %d samples\n", samples);
    return samples;
}

/**
 * 主测试函数
 */
void opus_test_task(void *pvParameters) {
    // 分配缓冲区
    int16_t *pcm_buffer = malloc(sizeof(int16_t) * FRAME_SIZE);
    unsigned char *encoded_buffer = malloc(sizeof(unsigned char) * MAX_PACKET_SIZE);
    int16_t *decoded_buffer = malloc(sizeof(int16_t) * FRAME_SIZE);
    
    if (!pcm_buffer || !encoded_buffer || !decoded_buffer) {
        printf("Failed to allocate buffers\n");
        goto cleanup;
    }
    
    // 初始化Opus编码器和解码器
    if (init_opus_encoder() != 0 || init_opus_decoder() != 0) {
        printf("Failed to initialize Opus encoder or decoder\n");
        goto cleanup;
    }
    
    printf("Starting Opus encode/decode test...\n");
    
    // 执行几次编码和解码操作
    for (int i = 0; i < 10; i++) {
        // 生成测试音频数据（不同频率的正弦波）
        generate_sine_wave(pcm_buffer, FRAME_SIZE, 440 + i * 100, SAMPLE_RATE, 0.5);
        
        // 编码
        int encoded_len = encode_pcm_frame(pcm_buffer, encoded_buffer, FRAME_SIZE);
        if (encoded_len <= 0) {
            printf("Encoding failed\n");
            continue;
        }
        
        // 解码
        int decoded_samples = decode_opus_frame(encoded_buffer, encoded_len, decoded_buffer, FRAME_SIZE);
        if (decoded_samples <= 0) {
            printf("Decoding failed\n");
            continue;
        }
        
        // 输出部分样本值进行比较
        printf("Original samples: %d %d %d\n", pcm_buffer[0], pcm_buffer[1], pcm_buffer[2]);
        printf("Decoded samples:  %d %d %d\n", decoded_buffer[0], decoded_buffer[1], decoded_buffer[2]);
        printf("---\n");
        
        vTaskDelay(pdMS_TO_TICKS(FRAME_SIZE_MS));
    }
    
    printf("Opus test completed\n");

cleanup:
    // 清理资源
    if (encoder) {
        opus_encoder_destroy(encoder);
    }
    if (decoder) {
        opus_decoder_destroy(decoder);
    }
    if (pcm_buffer) {
        free(pcm_buffer);
    }
    if (encoded_buffer) {
        free(encoded_buffer);
    }
    if (decoded_buffer) {
        free(decoded_buffer);
    }
    
    vTaskDelete(NULL);
}

void app_main(void) {
    printf("Opus Codec Example\n");
    printf("==================\n");
    
    // 创建测试任务
    xTaskCreate(opus_test_task, "opus_test", 4096, NULL, 5, NULL);
}