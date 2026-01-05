/**
 ****************************************************************************************************
 * @file        uart_audio.c
 * @author      Audio Serial Transfer
 * @version     V1.0
 * @date        2024-12-20
 * @brief       串口音频传输模块 - 支持录音和播放
 ****************************************************************************************************
 */

#include "uart_audio.h"
#include "i2s.h"
#include "es8388.h"
#include "mp3_decoder.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "esp_log.h"
#include "xl9555.h"
#include <string.h>

static const char *TAG = "UART_AUDIO";

static uart_port_t g_uart_num = UART_NUM_0;
static audio_mode_t g_mode = MODE_IDLE;
static TaskHandle_t g_rx_task_handle = NULL;
static TaskHandle_t g_record_task_handle = NULL;
static TaskHandle_t g_play_task_handle = NULL;
static volatile bool g_running = false;
static audio_format_t g_audio_format = AUDIO_FORMAT_PCM;

static uint8_t *g_audio_buf = NULL;
static QueueHandle_t g_play_queue = NULL;
static uint8_t *g_record_pcm_buf = NULL;
static size_t g_record_pcm_pos = 0;
static size_t g_record_pcm_max = 0;
static volatile bool g_recording_active = false;

typedef enum {
    PARSE_HEADER_0,
    PARSE_HEADER_1,
    PARSE_CMD,
    PARSE_LEN_L,
    PARSE_LEN_H,
    PARSE_DATA,
    PARSE_CHECKSUM,
} parse_state_t;

static uint8_t calc_checksum(const uint8_t *data, uint16_t len)
{
    uint8_t checksum = 0;
    for (uint16_t i = 0; i < len; i++) {
        checksum ^= data[i];
    }
    return checksum;
}

int uart_audio_send_frame(uint8_t cmd, const uint8_t *data, uint16_t len)
{
    uint8_t header[5];
    header[0] = FRAME_HEADER_0;
    header[1] = FRAME_HEADER_1;
    header[2] = cmd;
    header[3] = len & 0xFF;
    header[4] = (len >> 8) & 0xFF;

    uint8_t checksum = calc_checksum(header + 2, 3);
    if (data && len > 0) {
        checksum ^= calc_checksum(data, len);
    }

    uart_write_bytes(g_uart_num, (const char *)header, 5);
    if (data && len > 0) {
        uart_write_bytes(g_uart_num, (const char *)data, len);
    }
    uart_write_bytes(g_uart_num, (const char *)&checksum, 1);

    return 5 + len + 1;
}

/**
 * @brief       处理接收到的帧
 */
static void process_frame(uint8_t cmd, const uint8_t *data, uint16_t len)
{
    switch (cmd) {
        case CMD_START_RECORD:
            ESP_LOGI(TAG, "收到开始录音命令");
            if (g_mode == MODE_IDLE) {
                g_mode = MODE_RECORDING;
                es8388_adda_cfg(1, 1);
                es8388_input_cfg(0);
                es8388_mic_gain(8);
                es8388_output_cfg(1, 1);
                es8388_sai_cfg(0, 3);
                i2s_trx_start();
            }
            uart_audio_send_frame(CMD_ACK, (uint8_t *)&cmd, 1);
            break;

        case CMD_STOP_RECORD:
            ESP_LOGI(TAG, "收到停止录音命令");
            if (g_mode == MODE_RECORDING) {
                g_mode = MODE_IDLE;
                i2s_trx_stop();
            }
            uart_audio_send_frame(CMD_ACK, (uint8_t *)&cmd, 1);
            break;
            
        case CMD_START_PLAY:
            ESP_LOGI(TAG, "收到开始播放命令, 格式: %s",
                     g_audio_format == AUDIO_FORMAT_MP3 ? "MP3" : "PCM");
            if (g_mode == MODE_IDLE) {
                g_mode = MODE_PLAYING;
                xl9555_pin_write(SPK_EN_IO, 0);
                es8388_adda_cfg(1, 0);
                es8388_output_cfg(1, 1);
                es8388_sai_cfg(0, 3);
                es8388_hpvol_set(30);
                es8388_spkvol_set(0);
                i2s_trx_start();

                if (g_audio_format == AUDIO_FORMAT_MP3) {
                    mp3_decoder_init();
                }
            }
            uart_audio_send_frame(CMD_ACK, (uint8_t *)&cmd, 1);
            break;

        case CMD_STOP_PLAY:
            ESP_LOGI(TAG, "收到停止播放命令");
            if (g_mode == MODE_PLAYING) {
                g_mode = MODE_IDLE;
                i2s_trx_stop();
                xl9555_pin_write(SPK_EN_IO, 1);

                if (mp3_decoder_is_initialized()) {
                    mp3_decoder_deinit();
                }
            }
            g_audio_format = AUDIO_FORMAT_PCM;
            uart_audio_send_frame(CMD_ACK, (uint8_t *)&cmd, 1);
            break;
            
        case CMD_AUDIO_DATA:
            if (g_mode == MODE_PLAYING && len > 0 && g_audio_buf) {
                if (g_audio_format == AUDIO_FORMAT_MP3) {
                    mp3_decoder_feed(data, len);
                    static int last_sample_rate = 0;
                    int decode_count = 0;
                    while (decode_count < 3) {
                        int sample_rate = 0, channels = 0;
                        int samples = mp3_decoder_get_pcm((int16_t *)g_audio_buf,
                                                           FRAME_MAX_DATA_SIZE / sizeof(int16_t),
                                                           &sample_rate, &channels);
                        if (samples <= 0) {
                            break;
                        }
                        decode_count++;
                        if (sample_rate > 0 && sample_rate != last_sample_rate) {
                            ESP_LOGI(TAG, "设置 I2S 采样率: %d Hz", sample_rate);
                            i2s_set_samplerate_bits_sample(sample_rate, 16);
                            last_sample_rate = sample_rate;
                        }
                        if (channels == 1) {
                            int16_t *mono = (int16_t *)g_audio_buf;
                            static int16_t stereo_buf[4096];
                            for (int i = samples - 1; i >= 0; i--) {
                                stereo_buf[i * 2] = mono[i];
                                stereo_buf[i * 2 + 1] = mono[i];
                            }
                            i2s_tx_write((uint8_t *)stereo_buf, samples * 4);
                        } else {
                            size_t pcm_bytes = samples * channels * sizeof(int16_t);
                            i2s_tx_write(g_audio_buf, pcm_bytes);
                        }
                    }
                    static uint32_t mp3_frame_count = 0;
                    mp3_frame_count++;
                    if (mp3_frame_count % 50 == 1) {
                        ESP_LOGI(TAG, "MP3数据包 #%lu: 输入%d字节", mp3_frame_count, len);
                    }
                } else {
                    int16_t *mono_data = (int16_t *)data;
                    int16_t *stereo_data = (int16_t *)g_audio_buf;
                    uint16_t samples = len / 2;
                    for (uint16_t i = 0; i < samples; i++) {
                        stereo_data[i * 2] = mono_data[i];
                        stereo_data[i * 2 + 1] = mono_data[i];
                    }
                    size_t written = i2s_tx_write(g_audio_buf, len * 2);
                    static uint32_t frame_count = 0;
                    frame_count++;
                    if (frame_count % 100 == 1) {
                        ESP_LOGI(TAG, "PCM帧 #%lu: 输入%d字节, I2S写入%d字节",
                                 frame_count, len, (int)written);
                    }
                }
            }
            break;
        
        case CMD_SET_FORMAT:
            if (len >= 1) {
                g_audio_format = (audio_format_t)data[0];
                ESP_LOGI(TAG, "设置音频格式: %s",
                         g_audio_format == AUDIO_FORMAT_MP3 ? "MP3" : "PCM");
            }
            uart_audio_send_frame(CMD_ACK, (uint8_t *)&cmd, 1);
            break;

        case CMD_HANDSHAKE:
            ESP_LOGI(TAG, "收到握手命令");
            {
                uint8_t status = (uint8_t)g_mode;
                uart_audio_send_frame(CMD_ACK, &status, 1);
            }
            break;
            
        default:
            ESP_LOGW(TAG, "未知命令: 0x%02X", cmd);
            break;
    }
}

/**
 * @brief       串口接收任务 (优化版：批量读取)
 */
static void uart_rx_task(void *arg)
{
    parse_state_t state = PARSE_HEADER_0;
    uint8_t cmd = 0;
    uint16_t data_len = 0;
    uint16_t data_idx = 0;
    static uint8_t frame_data[FRAME_MAX_DATA_SIZE];
    uint8_t checksum_calc = 0;
    
    /* 批量读取缓冲区 */
    static uint8_t rx_buf[256];
    int buf_idx = 0;
    int buf_len = 0;
    
    ESP_LOGI(TAG, "串口接收任务启动 (批量读取模式)");
    
    while (g_running) {
        /* 如果缓冲区已处理完，读取新数据 */
        if (buf_idx >= buf_len) {
            buf_len = uart_read_bytes(g_uart_num, rx_buf, sizeof(rx_buf), pdMS_TO_TICKS(10));
            buf_idx = 0;
            if (buf_len <= 0) {
                buf_len = 0;
                continue;
            }
        }
        
        /* 处理缓冲区中的数据 */
        while (buf_idx < buf_len) {
            uint8_t byte = rx_buf[buf_idx++];
            
            switch (state) {
                case PARSE_HEADER_0:
                    if (byte == FRAME_HEADER_0) {
                        state = PARSE_HEADER_1;
                    }
                    break;
                    
                case PARSE_HEADER_1:
                    if (byte == FRAME_HEADER_1) {
                        state = PARSE_CMD;
                    } else {
                        state = PARSE_HEADER_0;
                    }
                    break;
                    
                case PARSE_CMD:
                    cmd = byte;
                    checksum_calc = byte;
                    state = PARSE_LEN_L;
                    break;
                    
                case PARSE_LEN_L:
                    data_len = byte;
                    checksum_calc ^= byte;
                    state = PARSE_LEN_H;
                    break;
                    
                case PARSE_LEN_H:
                    data_len |= (byte << 8);
                    checksum_calc ^= byte;
                    data_idx = 0;
                    if (data_len > 0 && data_len <= FRAME_MAX_DATA_SIZE) {
                        state = PARSE_DATA;
                    } else if (data_len == 0) {
                        state = PARSE_CHECKSUM;
                    } else {
                        ESP_LOGW(TAG, "数据长度无效: %d", data_len);
                        state = PARSE_HEADER_0;
                    }
                    break;
                    
                case PARSE_DATA:
                    frame_data[data_idx++] = byte;
                    checksum_calc ^= byte;
                    if (data_idx >= data_len) {
                        state = PARSE_CHECKSUM;
                    }
                    break;
                    
                case PARSE_CHECKSUM:
                    if (byte == checksum_calc) {
                        process_frame(cmd, frame_data, data_len);
                    } else {
                        ESP_LOGW(TAG, "校验和错误: 期望0x%02X, 收到0x%02X", checksum_calc, byte);
                    }
                    state = PARSE_HEADER_0;
                    break;
            }
        }
    }
    
    ESP_LOGI(TAG, "串口接收任务退出");
    vTaskDelete(NULL);
}

/**
 * @brief       录音任务
 */
static void record_task(void *arg)
{
    #define RECORD_BUF_SIZE  2048
    uint8_t *buf = heap_caps_malloc(RECORD_BUF_SIZE, MALLOC_CAP_DMA);
    if (!buf) {
        ESP_LOGE(TAG, "录音缓冲区分配失败");
        vTaskDelete(NULL);
        return;
    }

    ESP_LOGI(TAG, "录音任务启动");

    while (g_running) {
        if (g_mode == MODE_RECORDING) {
            size_t bytes_read = i2s_rx_read(buf, RECORD_BUF_SIZE);
            if (bytes_read > 0) {
                int16_t *stereo = (int16_t *)buf;
                int16_t *mono = (int16_t *)buf;
                size_t stereo_samples = bytes_read / sizeof(int16_t) / 2;

                for (size_t i = 0; i < stereo_samples; i++) {
                    mono[i] = (stereo[i * 2] + stereo[i * 2 + 1]) / 2;
                }

                size_t mono_bytes = stereo_samples * sizeof(int16_t);

                if (g_recording_active && g_record_pcm_buf && g_record_pcm_max > 0) {
                    size_t remain = g_record_pcm_max - g_record_pcm_pos;
                    size_t copy = mono_bytes <= remain ? mono_bytes : remain;
                    if (copy > 0) {
                        memcpy(g_record_pcm_buf + g_record_pcm_pos, buf, copy);
                        g_record_pcm_pos += copy;
                    }
                }

                size_t offset = 0;
                while (offset < mono_bytes) {
                    size_t chunk = (mono_bytes - offset > 512) ? 512 : (mono_bytes - offset);
                    uart_audio_send_frame(CMD_AUDIO_DATA, buf + offset, chunk);
                    offset += chunk;
                }
            }
        } else {
            vTaskDelay(pdMS_TO_TICKS(10));
        }
    }

    free(buf);
    ESP_LOGI(TAG, "录音任务退出");
    vTaskDelete(NULL);
}

/**
 * @brief       初始化串口音频模块
 */
esp_err_t uart_audio_init(uart_port_t uart_num, int tx_pin, int rx_pin)
{
    esp_err_t ret = ESP_OK;
    
    g_uart_num = uart_num;
    
    /* 串口配置 */
    uart_config_t uart_config = {
        .baud_rate = UART_AUDIO_BAUD_RATE,
        .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_DEFAULT,
    };
    
    ret = uart_param_config(uart_num, &uart_config);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "串口参数配置失败");
        return ret;
    }
    
    /* 设置引脚 */
    if (tx_pin >= 0 || rx_pin >= 0) {
        ret = uart_set_pin(uart_num, tx_pin, rx_pin, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
        if (ret != ESP_OK) {
            ESP_LOGE(TAG, "串口引脚配置失败");
            return ret;
        }
    }
    
    ret = uart_driver_install(uart_num, UART_BUF_SIZE * 2, UART_BUF_SIZE * 2, 0, NULL, 0);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "串口驱动安装失败");
        return ret;
    }
    
    if (g_record_pcm_buf == NULL) {
        g_record_pcm_max = AUDIO_SAMPLE_RATE * AUDIO_BITS_PER_SAMPLE / 8 * AUDIO_CHANNELS * 5;
        /* 优先尝试从 PSRAM 分配 */
        g_record_pcm_buf = heap_caps_malloc(g_record_pcm_max, MALLOC_CAP_SPIRAM);
        if (!g_record_pcm_buf) {
            ESP_LOGW(TAG, "PSRAM分配失败，尝试内部RAM");
            g_record_pcm_buf = heap_caps_malloc(g_record_pcm_max, MALLOC_CAP_DEFAULT);
        }
        
        if (!g_record_pcm_buf) {
            ESP_LOGE(TAG, "录音PCM缓冲区分配失败 (需 %d 字节)", (int)g_record_pcm_max);
            return ESP_ERR_NO_MEM;
        }
    }

    g_audio_buf = heap_caps_malloc(FRAME_MAX_DATA_SIZE * 2, MALLOC_CAP_DMA);
    if (!g_audio_buf) {
        ESP_LOGE(TAG, "音频缓冲区分配失败");
        return ESP_ERR_NO_MEM;
    }

    ESP_LOGI(TAG, "串口音频模块初始化完成, UART%d, 波特率: %d", uart_num, UART_AUDIO_BAUD_RATE);

    return ESP_OK;
}

/**
 * @brief       启动音频处理任务
 */
esp_err_t uart_audio_start(void)
{
    if (g_running) {
        return ESP_OK;
    }
    
    g_running = true;
    
    /* 创建串口接收任务 */
    xTaskCreatePinnedToCore(uart_rx_task, "uart_rx", 4096, NULL, 10, &g_rx_task_handle, 0);
    
    xTaskCreatePinnedToCore(record_task, "record", 4096, NULL, 10, &g_record_task_handle, 1);
    
    ESP_LOGI(TAG, "音频处理任务启动");
    
    return ESP_OK;
}

/**
 * @brief       停止音频处理
 */
void uart_audio_stop(void)
{
    g_running = false;
    g_mode = MODE_IDLE;
    vTaskDelay(pdMS_TO_TICKS(100));
}

/**
 * @brief       获取当前工作模式
 */
audio_mode_t uart_audio_get_mode(void)
{
    return g_mode;
}

/**
 * @brief       手动开始录音
 */
esp_err_t uart_audio_start_record(void)
{
    if (g_mode != MODE_IDLE) {
        return ESP_ERR_INVALID_STATE;
    }

    g_record_pcm_pos = 0;
    g_recording_active = true;
    g_mode = MODE_RECORDING;
    es8388_adda_cfg(0, 1);
    es8388_input_cfg(0);
    es8388_mic_gain(8);
    i2s_set_samplerate_bits_sample(AUDIO_SAMPLE_RATE, 16);
    i2s_trx_start();

    ESP_LOGI(TAG, "开始录音");
    return ESP_OK;
}

/**
 * @brief       手动停止录音
 */
void uart_audio_stop_record(void)
{
    if (g_mode == MODE_RECORDING) {
        g_recording_active = false;
        g_mode = MODE_IDLE;
        i2s_trx_stop();
        ESP_LOGI(TAG, "停止录音");
    }
}

bool uart_audio_get_record_data(const uint8_t **buf, size_t *len)
{
    if (!buf || !len) {
        return false;
    }
    if (!g_record_pcm_buf || g_record_pcm_pos == 0) {
        return false;
    }
    *buf = g_record_pcm_buf;
    *len = g_record_pcm_pos;
    return true;
}

void uart_audio_start_network_mp3(void)
{
    if (g_mode != MODE_IDLE) {
        return;
    }
    g_audio_format = AUDIO_FORMAT_MP3;
    g_mode = MODE_PLAYING;
    xl9555_pin_write(SPK_EN_IO, 0);
    es8388_adda_cfg(1, 0);
    es8388_output_cfg(1, 1);
    es8388_sai_cfg(0, 3);
    es8388_hpvol_set(20);
    es8388_spkvol_set(0);
    i2s_trx_start();
    if (!mp3_decoder_is_initialized()) {
        mp3_decoder_init();
    }
}

void uart_audio_feed_network_mp3(const uint8_t *data, size_t len)
{
    if (g_mode != MODE_PLAYING || !data || len == 0 || !g_audio_buf) {
        return;
    }
    if (g_audio_format != AUDIO_FORMAT_MP3) {
        return;
    }
    mp3_decoder_feed(data, len);
    static int last_sample_rate = 0;
    int decode_count = 0;
    while (decode_count < 3) {
        int sample_rate = 0;
        int channels = 0;
        int samples = mp3_decoder_get_pcm((int16_t *)g_audio_buf,
                                          FRAME_MAX_DATA_SIZE / sizeof(int16_t),
                                          &sample_rate, &channels);
        if (samples <= 0) {
            break;
        }
        decode_count++;
        if (sample_rate > 0 && sample_rate != last_sample_rate) {
            i2s_set_samplerate_bits_sample(sample_rate, 16);
            last_sample_rate = sample_rate;
        }
        if (channels == 1) {
            int16_t *mono = (int16_t *)g_audio_buf;
            static int16_t stereo_buf[4096];
            for (int i = samples - 1; i >= 0; i--) {
                stereo_buf[i * 2] = mono[i];
                stereo_buf[i * 2 + 1] = mono[i];
            }
            i2s_tx_write((uint8_t *)stereo_buf, samples * 4);
        } else {
            size_t pcm_bytes = samples * channels * sizeof(int16_t);
            i2s_tx_write(g_audio_buf, pcm_bytes);
        }
    }
}

void uart_audio_stop_network_mp3(void)
{
    if (g_mode == MODE_PLAYING) {
        g_mode = MODE_IDLE;
        i2s_trx_stop();
        xl9555_pin_write(SPK_EN_IO, 1);
        if (mp3_decoder_is_initialized()) {
            mp3_decoder_deinit();
        }
        g_audio_format = AUDIO_FORMAT_PCM;
    }
}
