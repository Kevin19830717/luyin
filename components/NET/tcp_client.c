#include "tcp_client.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "lwip/sockets.h"
#include "lwip/netdb.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include <string.h>
#include <errno.h>
#include <stdlib.h>
#include <inttypes.h>

static const char *TAG = "TCP_CLIENT";

static int sock = -1;
static struct sockaddr_in dest_addr;
static ai_text_callback_t text_callback = NULL;
static audio_data_callback_t audio_callback = NULL;
static char s_server_ip[32] = {0};
static int s_server_port = 0;
static char s_device_id[64] = {0};
static char s_version[32] = {0};
static bool s_is_connected = false;
static bool s_is_registered = false;
static SemaphoreHandle_t s_sock_mutex = NULL;

#define PROTOCOL_HEADER_SIZE 5
#define MSG_TYPE_REGISTER 1
#define MSG_TYPE_AUDIO 2
#define MSG_TYPE_ACK 3
#define MSG_TYPE_HEARTBEAT 4
#define MSG_TYPE_AI_TEXT 6
#define MSG_TYPE_TTS_AUDIO 7
#define MSG_TYPE_ERROR 255

static void build_message_header(uint8_t *buf, uint32_t len, uint8_t type)
{
    buf[0] = (len >> 24) & 0xFF;
    buf[1] = (len >> 16) & 0xFF;
    buf[2] = (len >> 8) & 0xFF;
    buf[3] = (len) & 0xFF;
    buf[4] = type;
}

static esp_err_t send_all(const uint8_t *buf, size_t len)
{
    size_t sent_total = 0;
    const size_t chunk_max = 1460;
    while (sent_total < len) {
        size_t to_send = len - sent_total;
        if (to_send > chunk_max) {
            to_send = chunk_max;
        }
        int sent = send(sock, buf + sent_total, to_send, 0);
        if (sent < 0) {
            if (errno == EAGAIN || errno == EWOULDBLOCK || errno == ETIMEDOUT || errno == ENOMEM || errno == ENOBUFS) {
                vTaskDelay(pdMS_TO_TICKS(20));
                continue;
            }
            ESP_LOGE(TAG, "send failed: errno %d, sent %u/%u", errno, (unsigned)sent_total, (unsigned)len);
            if (sock >= 0) {
                close(sock);
                sock = -1;
            }
            s_is_connected = false;
            s_is_registered = false;
            return ESP_FAIL;
        }
        if (sent == 0) {
            ESP_LOGE(TAG, "send returned 0, sent %u/%u", (unsigned)sent_total, (unsigned)len);
            if (sock >= 0) {
                close(sock);
                sock = -1;
            }
            s_is_connected = false;
            s_is_registered = false;
            return ESP_FAIL;
        }
        sent_total += (size_t)sent;
    }
    return ESP_OK;
}

static esp_err_t send_message(uint8_t msg_type, const uint8_t *data, uint32_t data_len)
{
    if (s_sock_mutex) {
        xSemaphoreTake(s_sock_mutex, portMAX_DELAY);
    }
    if (sock < 0) {
        if (s_sock_mutex) {
            xSemaphoreGive(s_sock_mutex);
        }
        return ESP_FAIL;
    }
    uint8_t header[PROTOCOL_HEADER_SIZE];
    build_message_header(header, data_len, msg_type);
    if (send_all(header, PROTOCOL_HEADER_SIZE) != ESP_OK) {
        if (s_sock_mutex) {
            xSemaphoreGive(s_sock_mutex);
        }
        return ESP_FAIL;
    }
    if (data_len > 0 && data) {
        if (send_all(data, data_len) != ESP_OK) {
            if (s_sock_mutex) {
                xSemaphoreGive(s_sock_mutex);
            }
            return ESP_FAIL;
        }
    }
    if (s_sock_mutex) {
        xSemaphoreGive(s_sock_mutex);
    }
    return ESP_OK;
}

static void handle_received_message(uint8_t msg_type, const uint8_t *data, uint32_t data_len)
{
    switch (msg_type) {
        case MSG_TYPE_ACK:
            s_is_registered = true;
            break;
        case MSG_TYPE_HEARTBEAT:
            break;
        case MSG_TYPE_AI_TEXT: {
            if (data_len > 0 && text_callback) {
                char *json_str = (char *)malloc(data_len + 1);
                if (json_str) {
                    memcpy(json_str, data, data_len);
                    json_str[data_len] = '\0';
                    text_callback(json_str, 0, 0.0);
                    free(json_str);
                }
            }
            break;
        }
        case MSG_TYPE_TTS_AUDIO: {
            if (data_len > 0 && audio_callback) {
                audio_callback(data, data_len);
            }
            break;
        }
        case MSG_TYPE_ERROR: {
            if (data && data_len) {
                ESP_LOGE(TAG, "Server error: %.*s", (int)data_len, data);
            }
            break;
        }
        default:
            ESP_LOGW(TAG, "Unknown msg type: %d", msg_type);
            break;
    }
}

static void tcp_task(void *arg)
{
    uint8_t header_buffer[PROTOCOL_HEADER_SIZE];
    uint8_t *data_buffer = NULL;
    TickType_t last_heartbeat_ticks = 0;
    TickType_t last_register_ticks = 0;

    while (1) {
        if (sock < 0) {
            sock = socket(AF_INET, SOCK_STREAM, IPPROTO_IP);
            if (sock < 0) {
                vTaskDelay(pdMS_TO_TICKS(2000));
                continue;
            }

            dest_addr.sin_addr.s_addr = inet_addr(s_server_ip);
            dest_addr.sin_family = AF_INET;
            dest_addr.sin_port = htons(s_server_port);

            int err = connect(sock, (struct sockaddr *)&dest_addr, sizeof(dest_addr));
            if (err != 0) {
                if (s_sock_mutex) {
                    xSemaphoreTake(s_sock_mutex, portMAX_DELAY);
                }
                close(sock);
                sock = -1;
                if (s_sock_mutex) {
                    xSemaphoreGive(s_sock_mutex);
                }
                vTaskDelay(pdMS_TO_TICKS(3000));
                continue;
            }

            s_is_connected = true;
            s_is_registered = false;
            last_heartbeat_ticks = xTaskGetTickCount();
            last_register_ticks = last_heartbeat_ticks;

            struct timeval tv;
            tv.tv_sec = 5;
            tv.tv_usec = 0;
            setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
            int ka = 1;
            setsockopt(sock, SOL_SOCKET, SO_KEEPALIVE, &ka, sizeof(ka));

            if (strlen(s_device_id) > 0) {
                char json_buffer[256];
                int len = snprintf(json_buffer, sizeof(json_buffer),
                                   "{\"device_id\":\"%s\",\"version\":\"%s\"}", s_device_id, s_version);
                send_message(MSG_TYPE_REGISTER, (uint8_t *)json_buffer, (uint32_t)len);
            }
        }

        int hdr_received = 0;
        while (hdr_received < PROTOCOL_HEADER_SIZE) {
            int r = recv(sock, header_buffer + hdr_received, PROTOCOL_HEADER_SIZE - hdr_received, 0);
            if (r < 0) {
                if (errno == EAGAIN || errno == EWOULDBLOCK || errno == ETIMEDOUT) {
                    TickType_t now = xTaskGetTickCount();
                    if ((now - last_heartbeat_ticks) >= pdMS_TO_TICKS(10000)) {
                        tcp_send_heartbeat();
                        last_heartbeat_ticks = now;
                    }
                    if (!s_is_registered && strlen(s_device_id) > 0 &&
                        (now - last_register_ticks) >= pdMS_TO_TICKS(5000)) {
                        char json_buffer[256];
                        int len = snprintf(json_buffer, sizeof(json_buffer),
                                           "{\"device_id\":\"%s\",\"version\":\"%s\"}", s_device_id, s_version);
                        send_message(MSG_TYPE_REGISTER, (uint8_t *)json_buffer, (uint32_t)len);
                        last_register_ticks = now;
                    }
                    vTaskDelay(pdMS_TO_TICKS(50));
                    continue;
                } else {
                    s_is_connected = false;
                    if (s_sock_mutex) {
                        xSemaphoreTake(s_sock_mutex, portMAX_DELAY);
                    }
                    if (sock >= 0) {
                        close(sock);
                    }
                    sock = -1;
                    if (s_sock_mutex) {
                        xSemaphoreGive(s_sock_mutex);
                    }
                    vTaskDelay(pdMS_TO_TICKS(3000));
                    break;
                }
            } else if (r == 0) {
                s_is_connected = false;
                if (s_sock_mutex) {
                    xSemaphoreTake(s_sock_mutex, portMAX_DELAY);
                }
                if (sock >= 0) {
                    close(sock);
                }
                sock = -1;
                if (s_sock_mutex) {
                    xSemaphoreGive(s_sock_mutex);
                }
                vTaskDelay(pdMS_TO_TICKS(3000));
                break;
            }
            hdr_received += r;
        }

        if (sock == -1) {
            continue;
        }

        uint32_t data_len = (header_buffer[0] << 24) | (header_buffer[1] << 16) |
                            (header_buffer[2] << 8) | header_buffer[3];
        uint8_t msg_type = header_buffer[4];

        if (data_len > 0) {
            data_buffer = (uint8_t *)malloc(data_len);
            if (!data_buffer) {
                close(sock);
                sock = -1;
                continue;
            }
            size_t received = 0;
            while (received < data_len) {
                int r = recv(sock, data_buffer + received, data_len - received, 0);
                if (r < 0) {
                    if (errno == EAGAIN || errno == EWOULDBLOCK || errno == ETIMEDOUT) {
                        vTaskDelay(pdMS_TO_TICKS(50));
                        continue;
                    } else {
                        free(data_buffer);
                        data_buffer = NULL;
                        if (s_sock_mutex) {
                            xSemaphoreTake(s_sock_mutex, portMAX_DELAY);
                        }
                        if (sock >= 0) {
                            close(sock);
                        }
                        sock = -1;
                        if (s_sock_mutex) {
                            xSemaphoreGive(s_sock_mutex);
                        }
                        s_is_connected = false;
                        vTaskDelay(pdMS_TO_TICKS(3000));
                        break;
                    }
                } else if (r == 0) {
                    free(data_buffer);
                    data_buffer = NULL;
                    if (s_sock_mutex) {
                        xSemaphoreTake(s_sock_mutex, portMAX_DELAY);
                    }
                    if (sock >= 0) {
                        close(sock);
                    }
                    sock = -1;
                    if (s_sock_mutex) {
                        xSemaphoreGive(s_sock_mutex);
                    }
                    s_is_connected = false;
                    vTaskDelay(pdMS_TO_TICKS(3000));
                    break;
                }
                received += r;
            }

            if (sock == -1) {
                continue;
            }

            handle_received_message(msg_type, data_buffer, data_len);
            free(data_buffer);
            data_buffer = NULL;
        } else {
            handle_received_message(msg_type, NULL, 0);
        }
    }
}

void tcp_client_init(const char *server_ip, int port)
{
    if (server_ip) {
        strncpy(s_server_ip, server_ip, sizeof(s_server_ip) - 1);
    }
    s_server_port = port;
    if (!s_sock_mutex) {
        s_sock_mutex = xSemaphoreCreateMutex();
    }
    xTaskCreate(tcp_task, "tcp_task", 8192, NULL, 5, NULL);
}

void tcp_register_callbacks(ai_text_callback_t text_cb, audio_data_callback_t audio_cb)
{
    text_callback = text_cb;
    audio_callback = audio_cb;
}

void tcp_send_device_register(const char *device_id, const char *version)
{
    if (device_id) {
        strncpy(s_device_id, device_id, sizeof(s_device_id) - 1);
    }
    if (version) {
        strncpy(s_version, version, sizeof(s_version) - 1);
    }
    if (s_is_connected) {
        char json_buffer[256];
        int len = snprintf(json_buffer, sizeof(json_buffer),
                           "{\"device_id\":\"%s\",\"version\":\"%s\"}", s_device_id, s_version);
        send_message(MSG_TYPE_REGISTER, (uint8_t *)json_buffer, (uint32_t)len);
    }
}

static void write_le16(uint8_t *p, uint16_t v)
{
    p[0] = v & 0xFF;
    p[1] = (v >> 8) & 0xFF;
}

static void write_le32(uint8_t *p, uint32_t v)
{
    p[0] = v & 0xFF;
    p[1] = (v >> 8) & 0xFF;
    p[2] = (v >> 16) & 0xFF;
    p[3] = (v >> 24) & 0xFF;
}

static void build_wav_header(uint8_t header[44],
                             uint32_t sample_rate,
                             uint16_t channels,
                             uint16_t bits_per_sample,
                             uint32_t pcm_size)
{
    uint32_t riff_size = 36 + pcm_size;
    memcpy(header, "RIFF", 4);
    write_le32(header + 4, riff_size);
    memcpy(header + 8, "WAVE", 4);
    memcpy(header + 12, "fmt ", 4);
    write_le32(header + 16, 16);
    write_le16(header + 20, 1);
    write_le16(header + 22, channels);
    write_le32(header + 24, sample_rate);
    uint32_t byte_rate = sample_rate * channels * (bits_per_sample / 8);
    write_le32(header + 28, byte_rate);
    uint16_t block_align = channels * (bits_per_sample / 8);
    write_le16(header + 32, block_align);
    write_le16(header + 34, bits_per_sample);
    memcpy(header + 36, "data", 4);
    write_le32(header + 40, pcm_size);
}

esp_err_t tcp_send_wav_pcm(const uint8_t *pcm, size_t pcm_size, uint32_t sample_rate, uint32_t channels)
{
    if (!pcm || pcm_size == 0) {
        return ESP_ERR_INVALID_ARG;
    }
    if (!s_is_connected) {
        return ESP_ERR_INVALID_STATE;
    }

    const char *fmt = "wav";
    size_t fmt_len = strlen(fmt);
    if (fmt_len > 255) {
        return ESP_ERR_INVALID_ARG;
    }

    uint8_t audio_hdr[4 + 4 + 1 + 8];
    size_t audio_hdr_len = 0;
    audio_hdr[audio_hdr_len++] = (sample_rate >> 24) & 0xFF;
    audio_hdr[audio_hdr_len++] = (sample_rate >> 16) & 0xFF;
    audio_hdr[audio_hdr_len++] = (sample_rate >> 8) & 0xFF;
    audio_hdr[audio_hdr_len++] = sample_rate & 0xFF;
    audio_hdr[audio_hdr_len++] = (channels >> 24) & 0xFF;
    audio_hdr[audio_hdr_len++] = (channels >> 16) & 0xFF;
    audio_hdr[audio_hdr_len++] = (channels >> 8) & 0xFF;
    audio_hdr[audio_hdr_len++] = channels & 0xFF;
    audio_hdr[audio_hdr_len++] = (uint8_t)fmt_len;
    memcpy(audio_hdr + audio_hdr_len, fmt, fmt_len);
    audio_hdr_len += fmt_len;

    uint8_t wav_header[44];
    build_wav_header(wav_header, sample_rate, (uint16_t)channels, 16, (uint32_t)pcm_size);

    uint32_t total_payload = (uint32_t)(audio_hdr_len + sizeof(wav_header) + pcm_size);
    uint8_t proto_header[PROTOCOL_HEADER_SIZE];
    build_message_header(proto_header, total_payload, MSG_TYPE_AUDIO);

    if (s_sock_mutex) {
        xSemaphoreTake(s_sock_mutex, portMAX_DELAY);
    }
    if (sock < 0) {
        if (s_sock_mutex) {
            xSemaphoreGive(s_sock_mutex);
        }
        return ESP_ERR_INVALID_STATE;
    }

    esp_err_t ret = ESP_OK;
    if (send_all(proto_header, sizeof(proto_header)) != ESP_OK) {
        ret = ESP_FAIL;
    }
    if (ret == ESP_OK && send_all(audio_hdr, audio_hdr_len) != ESP_OK) {
        ret = ESP_FAIL;
    }
    if (ret == ESP_OK && send_all(wav_header, sizeof(wav_header)) != ESP_OK) {
        ret = ESP_FAIL;
    }
    if (ret == ESP_OK && send_all(pcm, pcm_size) != ESP_OK) {
        ret = ESP_FAIL;
    }

    if (s_sock_mutex) {
        xSemaphoreGive(s_sock_mutex);
    }
    return ret;
}

void tcp_send_heartbeat(void)
{
    if (!s_is_connected) {
        return;
    }
    char json_buffer[128];
    int len = snprintf(json_buffer, sizeof(json_buffer), "{\"type\":\"ping\"}");
    send_message(MSG_TYPE_HEARTBEAT, (uint8_t *)json_buffer, (uint32_t)len);
}

