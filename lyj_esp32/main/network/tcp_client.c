#include "tcp_client.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "lwip/sockets.h"
#include "lwip/netdb.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <string.h>
#include <errno.h>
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

#define PROTOCOL_HEADER_SIZE 5
#define MSG_TYPE_REGISTER 1
#define MSG_TYPE_AUDIO 2
#define MSG_TYPE_ACK 3
#define MSG_TYPE_HEARTBEAT 4
#define MSG_TYPE_AI_TEXT 6
#define MSG_TYPE_TTS_AUDIO 7
#define MSG_TYPE_ERROR 255

static void build_message_header(uint8_t *buffer, uint32_t data_len, uint8_t msg_type) {
    buffer[0] = (data_len >> 24) & 0xFF;
    buffer[1] = (data_len >> 16) & 0xFF;
    buffer[2] = (data_len >> 8) & 0xFF;
    buffer[3] = data_len & 0xFF;
    buffer[4] = msg_type;
}

static esp_err_t send_message(uint8_t msg_type, const uint8_t *data, uint32_t data_len) {
    if (sock < 0) return ESP_FAIL;
    uint8_t *message = (uint8_t *)malloc(PROTOCOL_HEADER_SIZE + data_len);
    if (!message) return ESP_FAIL;

    build_message_header(message, data_len, msg_type);
    if (data_len > 0) {
        memcpy(message + PROTOCOL_HEADER_SIZE, data, data_len);
    }

    int sent = send(sock, message, PROTOCOL_HEADER_SIZE + data_len, 0);
    free(message);

    if (sent < 0) {
        ESP_LOGE(TAG, "Failed to send message: errno %d", errno);
        return ESP_FAIL;
    }
    return ESP_OK;
}

static void handle_received_message(uint8_t msg_type, const uint8_t *data, uint32_t data_len) {
    switch (msg_type) {
        case MSG_TYPE_ACK:
            ESP_LOGI(TAG, "Server acknowledged (Register/Text)");
            s_is_registered = true;
            break;
        case MSG_TYPE_HEARTBEAT:
            ESP_LOGD(TAG, "Heartbeat acknowledged");
            break;
        case MSG_TYPE_AI_TEXT: {
            if (data_len > 0 && text_callback) {
                // Ensure null-termination for string operations
                char *json_str = (char *)malloc(data_len + 1);
                if (json_str) {
                    memcpy(json_str, data, data_len);
                    json_str[data_len] = '\0';
                    
                    // Simple manual JSON parsing for "content"
                    char *content_start = strstr(json_str, "\"content\":\"");
                    if (content_start) {
                        content_start += 11;
                        char *content_end = strchr(content_start, '"');
                        if (content_end) {
                            *content_end = '\0';
                            text_callback(content_start, 0, 0.0);
                        }
                    } else {
                        // If "content" not found, pass the whole raw string or handle otherwise
                        // For now, try to find "message" which might be used in text_received
                        char *msg_start = strstr(json_str, "\"message\":\"");
                        if (msg_start) {
                             msg_start += 11;
                             char *msg_end = strchr(msg_start, '"');
                             if (msg_end) {
                                 *msg_end = '\0';
                                 text_callback(msg_start, 0, 0.0);
                             }
                        }
                    }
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
        default: {
            ESP_LOGW(TAG, "Unknown message type: %d", msg_type);
            break;
        }
    }
}

static void tcp_task(void *arg) {
    uint8_t header_buffer[PROTOCOL_HEADER_SIZE];
    uint8_t *data_buffer = NULL;

    while (1) {
        if (sock < 0) {
            ESP_LOGI(TAG, "Connecting to %s:%d...", s_server_ip, s_server_port);
            
            sock = socket(AF_INET, SOCK_STREAM, IPPROTO_IP);
            if (sock < 0) {
                ESP_LOGE(TAG, "Unable to create socket: errno %d", errno);
                vTaskDelay(pdMS_TO_TICKS(2000));
                continue;
            }

            dest_addr.sin_addr.s_addr = inet_addr(s_server_ip);
            dest_addr.sin_family = AF_INET;
            dest_addr.sin_port = htons(s_server_port);

            int err = connect(sock, (struct sockaddr *)&dest_addr, sizeof(dest_addr));
            if (err != 0) {
                ESP_LOGE(TAG, "Socket unable to connect: errno %d", errno);
                close(sock);
                sock = -1;
                vTaskDelay(pdMS_TO_TICKS(3000));
                continue;
            }

            ESP_LOGI(TAG, "Successfully connected");
            s_is_connected = true;
            s_is_registered = false;

            struct timeval tv;
            tv.tv_sec = 5;
            tv.tv_usec = 0;
            setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));

            int ka = 1;
            setsockopt(sock, SOL_SOCKET, SO_KEEPALIVE, &ka, sizeof(ka));

            // Auto-register if ID is set
            if (strlen(s_device_id) > 0) {
                char json_buffer[256];
                int len = snprintf(json_buffer, sizeof(json_buffer), "{\"device_id\":\"%s\",\"version\":\"%s\"}", s_device_id, s_version);
                send_message(MSG_TYPE_REGISTER, (uint8_t *)json_buffer, (uint32_t)len);
                ESP_LOGI(TAG, "Sent registration request");
            }
        }

        // Receive loop
        int hdr_received = 0;
        while (hdr_received < PROTOCOL_HEADER_SIZE) {
            int r = recv(sock, header_buffer + hdr_received, PROTOCOL_HEADER_SIZE - hdr_received, 0);
            if (r < 0) {
                if (errno == EAGAIN || errno == EWOULDBLOCK || errno == ETIMEDOUT) {
                    // Timeout/no data: keep the connection and continue waiting
                    vTaskDelay(pdMS_TO_TICKS(50));
                    continue;
                } else {
                    ESP_LOGE(TAG, "recv header failed: errno %d", errno);
                    s_is_connected = false;
                    close(sock);
                    sock = -1;
                    vTaskDelay(pdMS_TO_TICKS(3000));
                    break;
                }
            } else if (r == 0) {
                ESP_LOGW(TAG, "Connection closed by server");
                s_is_connected = false;
                close(sock);
                sock = -1;
                vTaskDelay(pdMS_TO_TICKS(3000));
                break;
            }
            hdr_received += r;
        }
        if (sock == -1) continue;

        uint32_t data_len = (header_buffer[0] << 24) | (header_buffer[1] << 16) | (header_buffer[2] << 8) | header_buffer[3];
        uint8_t msg_type = header_buffer[4];

        if (data_len > 0) {
            data_buffer = (uint8_t *)malloc(data_len);
            if (!data_buffer) {
                ESP_LOGE(TAG, "Failed to allocate memory for data: %" PRIu32, data_len);
                // Flush socket? Or just close.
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
                        ESP_LOGE(TAG, "recv data failed: errno %d", errno);
                        free(data_buffer);
                        data_buffer = NULL;
                        close(sock);
                        sock = -1;
                        s_is_connected = false;
                        vTaskDelay(pdMS_TO_TICKS(3000));
                        break;
                    }
                } else if (r == 0) {
                    ESP_LOGW(TAG, "Connection closed by server during data recv");
                    free(data_buffer);
                    data_buffer = NULL;
                    close(sock);
                    sock = -1;
                    s_is_connected = false;
                    vTaskDelay(pdMS_TO_TICKS(3000));
                    break;
                }
                received += r;
            }

            if (sock == -1) continue; // Loop broke due to error

            handle_received_message(msg_type, data_buffer, data_len);
            free(data_buffer);
            data_buffer = NULL;
        } else {
            handle_received_message(msg_type, NULL, 0);
        }
    }
}

void tcp_client_init(const char *server_ip, int port) {
    if (server_ip) strncpy(s_server_ip, server_ip, sizeof(s_server_ip) - 1);
    s_server_port = port;

    xTaskCreate(tcp_task, "tcp_task", 8192, NULL, 5, NULL);
}

void tcp_register_callbacks(ai_text_callback_t text_cb, audio_data_callback_t audio_cb) {
    text_callback = text_cb;
    audio_callback = audio_cb;
}

void tcp_send_device_register(const char *device_id, const char *version) {
    if (device_id) strncpy(s_device_id, device_id, sizeof(s_device_id) - 1);
    if (version) strncpy(s_version, version, sizeof(s_version) - 1);
    
    // If already connected, send immediately
    if (s_is_connected) {
        char json_buffer[256];
        int len = snprintf(json_buffer, sizeof(json_buffer), "{\"device_id\":\"%s\",\"version\":\"%s\"}", s_device_id, s_version);
        send_message(MSG_TYPE_REGISTER, (uint8_t *)json_buffer, (uint32_t)len);
    }
}

void tcp_send_audio_data(const uint8_t *audio_data, size_t audio_size, uint32_t sample_rate, uint32_t channels, const char *format) {
    if (!s_is_connected) return;

    size_t format_len = strlen(format);
    size_t total_size = 4 + 4 + 1 + format_len + audio_size;
    
    uint8_t *buffer = (uint8_t *)malloc(total_size);
    if (!buffer) return;

    uint8_t *ptr = buffer;
    *ptr++ = (sample_rate >> 24) & 0xFF;
    *ptr++ = (sample_rate >> 16) & 0xFF;
    *ptr++ = (sample_rate >> 8) & 0xFF;
    *ptr++ = sample_rate & 0xFF;
    *ptr++ = (channels >> 24) & 0xFF;
    *ptr++ = (channels >> 16) & 0xFF;
    *ptr++ = (channels >> 8) & 0xFF;
    *ptr++ = channels & 0xFF;
    *ptr++ = (uint8_t)format_len;
    memcpy(ptr, format, format_len);
    ptr += format_len;
    memcpy(ptr, audio_data, audio_size);

    send_message(MSG_TYPE_AUDIO, buffer, (uint32_t)total_size);
    free(buffer);
}

void tcp_send_heartbeat(void) {
    if (!s_is_connected) return;

    char json_buffer[128];
    double ts = (double)xTaskGetTickCount() * portTICK_PERIOD_MS / 1000.0;
    int len = snprintf(json_buffer, sizeof(json_buffer), "{\"type\":\"ping\",\"timestamp\":%.1f}", ts);
    send_message(MSG_TYPE_HEARTBEAT, (uint8_t *)json_buffer, (uint32_t)len);
}
