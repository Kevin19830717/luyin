/*
 * ESP32-S3 智能对话机器人客户端示例
 * 使用WebSocket连接到Django后端
 *
 * 功能：
 * - 设备注册和心跳
 * - 实时音频流上传
 * - 流式AI对话接收
 * - 自动重连机制
 */

#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>
#include <driver/i2s.h>

// WiFi配置
const char* ssid = "your_wifi_ssid";
const char* password = "your_wifi_password";

// 服务器配置
const char* serverHost = "192.168.1.100";  // 替换为你的服务器IP
const int serverPort = 8000;
const char* serverPath = "/ws/esp32/";

// 音频配置
#define I2S_WS 15
#define I2S_SD 13
#define I2S_SCK 14
#define SAMPLE_RATE 16000
#define BITS_PER_SAMPLE 16
#define CHANNELS 1
#define BUFFER_SIZE 1024
#define AUDIO_BUFFER_SIZE 4096  // 256ms音频缓冲

WebSocketsClient webSocket;
TaskHandle_t audioTaskHandle;

// 音频缓冲区
uint8_t audioBuffer[AUDIO_BUFFER_SIZE];
volatile size_t audioBufferIndex = 0;
bool isRecording = false;

// 对话状态
String deviceId = "";
String conversationId = "";
bool isConnected = false;
unsigned long lastHeartbeat = 0;
const unsigned long HEARTBEAT_INTERVAL = 25000; // 25秒

// 重连配置
unsigned long lastReconnectAttempt = 0;
const unsigned long RECONNECT_INTERVAL = 5000; // 5秒
int reconnectAttempts = 0;
const int MAX_RECONNECT_ATTEMPTS = 5;

// I2S配置
i2s_config_t i2s_config = {
    .mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX),
    .sample_rate = SAMPLE_RATE,
    .bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT,
    .channel_format = I2S_CHANNEL_FMT_ONLY_LEFT,
    .communication_format = I2S_COMM_FORMAT_I2S,
    .intr_alloc_flags = ESP_INTR_FLAG_LEVEL1,
    .dma_buf_count = 8,
    .dma_buf_len = 64,
    .use_apll = false,
    .tx_desc_auto_clear = false,
    .fixed_mclk = 0
};

i2s_pin_config_t pin_config = {
    .bck_io_num = I2S_SCK,
    .ws_io_num = I2S_WS,
    .data_out_num = I2S_PIN_NO_CHANGE,
    .data_in_num = I2S_SD
};

// WebSocket事件处理
void webSocketEvent(WStype_t type, uint8_t * payload, size_t length) {
    switch(type) {
        case WStype_DISCONNECTED:
            Serial.println("[WebSocket] 断开连接");
            isConnected = false;
            scheduleReconnect();
            break;

        case WStype_CONNECTED:
            Serial.println("[WebSocket] 连接成功");
            isConnected = true;
            reconnectAttempts = 0;
            registerDevice();
            break;

        case WStype_TEXT:
            handleWebSocketMessage(payload, length);
            break;

        case WStype_ERROR:
            Serial.println("[WebSocket] 连接错误");
            isConnected = false;
            break;

        default:
            break;
    }
}

// 处理WebSocket消息
void handleWebSocketMessage(uint8_t * payload, size_t length) {
    String message = String((char*)payload);
    Serial.println("[WebSocket] 收到消息: " + message);

    DynamicJsonDocument doc(4096);
    DeserializationError error = deserializeJson(doc, message);

    if (error) {
        Serial.println("[JSON] 解析失败: " + String(error.c_str()));
        return;
    }

    String messageType = doc["type"];

    if (messageType == "registration_success") {
        deviceId = doc["device_id"];
        Serial.println("[设备] 注册成功，ID: " + deviceId);

    } else if (messageType == "registration_failed") {
        Serial.println("[设备] 注册失败: " + doc["error"].as<String>());
        delay(1000);
        registerDevice();

    } else if (messageType == "heartbeat_ack") {
        Serial.println("[心跳] 确认收到");
        lastHeartbeat = millis();

    } else if (messageType == "speech_recognition") {
        String text = doc["text"];
        conversationId = doc["conversation_id"];
        Serial.println("[语音识别] 结果: " + text);

        // 可以在这里添加TTS播放识别结果的代码
        playSpeechRecognitionResult(text);

    } else if (messageType == "chat_start") {
        Serial.println("[AI对话] 开始");
        conversationId = doc["conversation_id"];

    } else if (messageType == "chat_content") {
        String content = doc["content"];
        Serial.print(content);  // 实时输出AI响应

        // 可以在这里添加TTS流式播放的代码
        streamTTSContent(content);

    } else if (messageType == "chat_end") {
        String fullResponse = doc["full_response"];
        Serial.println("\n[AI对话] 完成: " + fullResponse);

        // 播放完整AI响应
        playAIResponse(fullResponse);

    } else if (messageType == "error") {
        String errorMsg = doc["error"];
        bool shouldThrottle = doc["should_throttle"] | false;
        Serial.println("[错误] " + errorMsg);

        if (shouldThrottle) {
            Serial.println("[限制] 错误次数过多，暂时限制请求");
            delay(5000);  // 等待5秒
        }
    }
}

// 注册设备
void registerDevice() {
    if (!isConnected) return;

    DynamicJsonDocument doc(1024);
    doc["type"] = "register_device";
    doc["device_id"] = deviceId.isEmpty() ? ("esp32_" + WiFi.macAddress()) : deviceId;

    JsonObject deviceInfo = doc.createNestedObject("device_info");
    deviceInfo["firmware_version"] = "1.0.0";
    deviceInfo["board_type"] = "ESP32-S3";
    deviceInfo["audio_sample_rate"] = SAMPLE_RATE;
    deviceInfo["audio_channels"] = CHANNELS;

    String message;
    serializeJson(doc, message);
    webSocket.sendTXT(message);

    Serial.println("[设备] 发送注册请求");
}

// 发送心跳
void sendHeartbeat() {
    if (!isConnected || deviceId.isEmpty()) return;

    DynamicJsonDocument doc(256);
    doc["type"] = "heartbeat";
    doc["device_id"] = deviceId;

    String message;
    serializeJson(doc, message);
    webSocket.sendTXT(message);
}

// 发送音频数据
void sendAudioData(uint8_t* audioData, size_t dataSize) {
    if (!isConnected || deviceId.isEmpty()) return;

    // 将音频数据编码为base64
    String base64Audio = base64::encode(audioData, dataSize);

    DynamicJsonDocument doc(4096);
    doc["type"] = "audio_data";
    doc["audio_data"] = base64Audio;
    doc["format"] = "pcm";
    doc["sample_rate"] = SAMPLE_RATE;
    doc["channels"] = CHANNELS;
    doc["conversation_id"] = conversationId;

    String message;
    serializeJson(doc, message);
    webSocket.sendTXT(message);
}

// 发送聊天请求
void sendChatRequest(String text) {
    if (!isConnected || deviceId.isEmpty()) return;

    DynamicJsonDocument doc(2048);
    doc["type"] = "chat_request";
    doc["text"] = text;
    doc["conversation_id"] = conversationId;

    String message;
    serializeJson(doc, message);
    webSocket.sendTXT(message);
}

// 音频录制任务
void audioRecordingTask(void *pvParameters) {
    while (true) {
        if (isRecording && audioBufferIndex < AUDIO_BUFFER_SIZE - BUFFER_SIZE) {
            size_t bytesRead = 0;
            i2s_read(I2S_NUM_0, &audioBuffer[audioBufferIndex], BUFFER_SIZE, &bytesRead, portMAX_DELAY);

            if (bytesRead > 0) {
                audioBufferIndex += bytesRead;

                // 如果缓冲区快满了，发送数据
                if (audioBufferIndex >= AUDIO_BUFFER_SIZE - BUFFER_SIZE) {
                    sendAudioData(audioBuffer, audioBufferIndex);
                    audioBufferIndex = 0;
                }
            }
        }
        vTaskDelay(10 / portTICK_PERIOD_MS);  // 10ms延迟
    }
}

// 开始录音
void startRecording() {
    isRecording = true;
    audioBufferIndex = 0;
    i2s_start(I2S_NUM_0);
    Serial.println("[录音] 开始");
}

// 停止录音
void stopRecording() {
    isRecording = false;
    i2s_stop(I2S_NUM_0);

    // 发送剩余的音频数据
    if (audioBufferIndex > 0) {
        sendAudioData(audioBuffer, audioBufferIndex);
        audioBufferIndex = 0;
    }

    Serial.println("[录音] 停止");
}

// 语音识别结果播放（需要TTS模块）
void playSpeechRecognitionResult(String text) {
    // 这里添加TTS播放代码
    Serial.println("[TTS] 播放识别结果: " + text);
}

// 流式TTS播放
void streamTTSContent(String content) {
    // 这里添加流式TTS播放代码
    Serial.print("[TTS流式] " + content);
}

// AI响应播放
void playAIResponse(String response) {
    // 这里添加完整AI响应播放代码
    Serial.println("[TTS] 播放AI响应: " + response);
}

// 调度重连
void scheduleReconnect() {
    if (reconnectAttempts >= MAX_RECONNECT_ATTEMPTS) {
        Serial.println("[重连] 达到最大重试次数，等待手动重连");
        return;
    }

    unsigned long now = millis();
    if (now - lastReconnectAttempt >= RECONNECT_INTERVAL) {
        lastReconnectAttempt = now;
        reconnectAttempts++;
        Serial.println("[重连] 尝试重连 (" + String(reconnectAttempts) + "/" + String(MAX_RECONNECT_ATTEMPTS) + ")");

        webSocket.disconnect();
        delay(1000);
        connectWebSocket();
    }
}

// 连接WebSocket
void connectWebSocket() {
    String wsUrl = String(serverHost) + ":" + String(serverPort) + serverPath;
    Serial.println("[WebSocket] 连接到: " + wsUrl);

    webSocket.begin(serverHost, serverPort, serverPath);
    webSocket.onEvent(webSocketEvent);
    webSocket.setReconnectInterval(5000);
}

// 初始化I2S
void initI2S() {
    i2s_driver_install(I2S_NUM_0, &i2s_config, 0, NULL);
    i2s_set_pin(I2S_NUM_0, &pin_config);
    i2s_zero_dma_buffer(I2S_NUM_0);
    Serial.println("[I2S] 初始化完成");
}

// 连接WiFi
void connectWiFi() {
    Serial.print("[WiFi] 连接到 ");
    Serial.println(ssid);

    WiFi.begin(ssid, password);

    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }

    Serial.println("");
    Serial.println("[WiFi] 连接成功");
    Serial.println("[WiFi] IP地址: " + WiFi.localIP().toString());
}

void setup() {
    Serial.begin(115200);
    Serial.println("[系统] ESP32-S3 智能对话机器人启动");

    // 连接WiFi
    connectWiFi();

    // 初始化I2S
    initI2S();

    // 创建音频录制任务
    xTaskCreatePinnedToCore(
        audioRecordingTask,
        "AudioTask",
        4096,
        NULL,
        1,
        &audioTaskHandle,
        1
    );

    // 连接WebSocket
    connectWebSocket();
}

void loop() {
    webSocket.loop();

    // 定期发送心跳
    if (isConnected && millis() - lastHeartbeat >= HEARTBEAT_INTERVAL) {
        sendHeartbeat();
    }

    // 检查重连
    if (!isConnected && millis() - lastReconnectAttempt >= RECONNECT_INTERVAL) {
        scheduleReconnect();
    }

    // 示例：检测按键开始/停止录音
    // 这里需要根据你的硬件添加按键检测代码
    // if (buttonPressed()) {
    //     if (!isRecording) {
    //         startRecording();
    //     } else {
    //         stopRecording();
    //     }
    // }

    delay(100);
}
