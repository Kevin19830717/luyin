/**
 ****************************************************************************************************
 * @file        uart_audio.h
 * @author      Audio Serial Transfer
 * @version     V1.0
 * @date        2024-12-20
 * @brief       串口音频传输模块 - 支持录音和播放
 ****************************************************************************************************
 */

#ifndef __UART_AUDIO_H__
#define __UART_AUDIO_H__

#include <stdint.h>
#include <stdbool.h>
#include "esp_err.h"
#include "driver/uart.h"

#define AUDIO_SAMPLE_RATE       16000
#define AUDIO_BITS_PER_SAMPLE   16
#define AUDIO_CHANNELS          1
#define AUDIO_FRAME_SIZE        512

#define UART_AUDIO_BAUD_RATE    230400
#define UART_BUF_SIZE           4096

#define FRAME_HEADER_0          0xAA
#define FRAME_HEADER_1          0x55
#define FRAME_MAX_DATA_SIZE     2048

typedef enum {
    AUDIO_FORMAT_PCM = 0x00,
    AUDIO_FORMAT_MP3 = 0x01,
} audio_format_t;

typedef enum {
    CMD_START_RECORD    = 0x01,
    CMD_STOP_RECORD     = 0x02,
    CMD_AUDIO_DATA      = 0x03,
    CMD_START_PLAY      = 0x04,
    CMD_STOP_PLAY       = 0x05,
    CMD_HANDSHAKE       = 0x06,
    CMD_ACK             = 0x07,
    CMD_SET_FORMAT      = 0x08,
} audio_cmd_t;

typedef enum {
    MODE_IDLE = 0,
    MODE_RECORDING,
    MODE_PLAYING,
} audio_mode_t;

typedef struct {
    uint8_t header[2];
    uint8_t cmd;
    uint16_t length;
    uint8_t data[FRAME_MAX_DATA_SIZE];
    uint8_t checksum;
} __attribute__((packed)) audio_frame_t;

esp_err_t uart_audio_init(uart_port_t uart_num, int tx_pin, int rx_pin);
esp_err_t uart_audio_start(void);
void uart_audio_stop(void);
audio_mode_t uart_audio_get_mode(void);
esp_err_t uart_audio_start_record(void);
void uart_audio_stop_record(void);
int uart_audio_send_frame(uint8_t cmd, const uint8_t *data, uint16_t len);
bool uart_audio_get_record_data(const uint8_t **buf, size_t *len);
void uart_audio_start_network_mp3(void);
void uart_audio_feed_network_mp3(const uint8_t *data, size_t len);
void uart_audio_stop_network_mp3(void);

#endif
