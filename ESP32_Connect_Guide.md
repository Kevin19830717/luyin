# ESP32 音频助手对接文档

本文档详细说明了 ESP32 端与 Python Django 后端对接的完整流程、协议规范及开发注意事项。

## 1. 系统架构

*   **后端**: Python Django + TCP Server (Socket) + Spark Lite (大模型) + 讯飞 TTS (流式语音合成)
*   **硬件**: ESP32-S3 (推荐) + ES8388 音频编解码芯片
*   **通信协议**: 自定义 TCP 协议 (4字节长度 + 1字节类型 + 负载数据)
*   **音频格式**:
    *   **上行 (ESP32 -> Server)**: Opus 编码音频 (16kHz, 1通道)
    *   **下行 (Server -> ESP32)**: MP3 格式音频 (讯飞 TTS 生成, `aue=lame`, `sfl=1`)

## 2. 硬件连接与配置

### 2.1 ES8388 音频模块连接 (DWESP32S3 参考)

请确保 `i2s_manager.h` 和 `es8388_driver.c` 中的引脚定义与实际硬件一致：

*   **I2C 控制接口** (用于配置 ES8388 寄存器):
    *   SCL: GPIO 42
    *   SDA: GPIO 41
*   **I2S 音频接口** (全双工):
    *   MCLK: GPIO 3
    *   BCLK: GPIO 46
    *   LRCK (WS): GPIO 9
    *   DIN (ESP32 Rx): GPIO 10
    *   DOUT (ESP32 Tx): GPIO 14

### 2.2 按键与 LED

*   **录音按键**: 默认使用 **BOOT 键 (GPIO 0)**。
    *   *注意*: 如果您的开发板上有 `key0`, `key1` 等其他按键且未生效，请检查这些按键是否连接到 GPIO 0 以外的引脚，或者是否通过 IO 扩展芯片 (如 XL9555) 连接。目前代码默认仅支持 GPIO 直连按键。
*   **LED 指示灯**: GPIO 1 (已在 `Kconfig` 中默认配置)。

## 3. 开发环境搭建 (推荐 VS Code + ESP-IDF)

### 3.1 为什么推荐 ESP-IDF 插件?
虽然 PlatformIO 也很流行，但对于 ESP32-S3 的一些特定功能 (如最新的 I2S 驱动、分区表定制、Opus 库集成)，官方的 ESP-IDF 提供了更好的原生支持和更灵活的 `menuconfig` 配置工具。

### 3.2 安装步骤
1.  **下载 VS Code**: 安装 Visual Studio Code。
2.  **安装插件**: 在扩展商店搜索并安装 "Espressif IDF"。
3.  **配置环境**:
    *   按 `F1` 或 `Ctrl+Shift+P`，输入 `ESP-IDF: Configure ESP-IDF Extension`。
    *   选择 "Express" (快速安装)。
    *   选择 ESP-IDF 版本 (建议 v5.1 或更高)。
    *   等待下载并安装工具链。
4.  **打开项目**: 使用 VS Code 打开 `lyj_esp32` 文件夹。

### 3.3 编译与烧录
1.  **设置目标芯片**: 点击底部状态栏的芯片图标，选择 `esp32s3`。
2.  **配置项目**: 点击底部齿轮图标 (`SDK Configuration Editor`)，可以修改 GPIO、WiFi SSID 等配置。
    *   *重要*: 确保 `Partition Table` 设置为 `Custom partition table CSV`，以支持 SPIFFS 本地存储。
3.  **编译**: 点击底部圆柱体图标 (`Build`)。
4.  **烧录**: 连接 ESP32，点击闪电图标 (`Flash`)。
5.  **监控**: 点击插头图标 (`Monitor`) 查看串口日志。

## 4. TCP 通信协议

ESP32 与服务器之间通过 TCP 长连接通信。所有消息包含 **5字节包头**：

| 偏移 | 长度 | 说明 |
| :--- | :--- | :--- |
| 0 | 4字节 | **数据长度** (Big Endian, 不包含包头本身) |
| 4 | 1字节 | **消息类型** (Message Type) |
| 5 | N字节 | **负载数据** (JSON 或 二进制音频) |

### 4.1 消息类型定义

*   `1`: **设备注册** (JSON) - ESP32 发送
*   `2`: **音频数据** (二进制) - ESP32 发送 (Opus 帧)
*   `3`: **通用 ACK/聊天响应** (JSON) - 服务器回复
*   `4`: **心跳包** (JSON) - 双向
*   `6`: **AI 文字流** (JSON) - 服务器发送 (打字机效果)
*   `7`: **TTS 音频流** (二进制) - 服务器发送 (MP3 数据块)
*   `255`: **错误消息** (JSON)

### 4.2 关键流程

1.  **连接与注册**:
    *   ESP32 连接 TCP Server (默认端口 8888)。
    *   发送类型 `1` 注册包: `{"device_id": "...", "version": "..."}`。
    *   服务器回复类型 `3` 确认。

2.  **语音交互**:
    *   **按住按键**: ESP32 开始录音，LED 亮起。
    *   **松开按键**:
        *   ESP32 停止录音。
        *   ESP32 将录制的 PCM 音频编码为 Opus。
        *   ESP32 将 Opus 数据封装并通过 TCP 发送 (类型 `2`)。
        *   同时，ESP32 将原始录音保存为本地 WAV 文件 (如 `/spiffs/rec_0.wav`) 用于调试。
    *   **服务器处理**:
        *   接收 Opus 数据 -> 解码为 PCM -> 识别 (Whisper) -> 大模型 (Spark Lite)。
        *   生成的文字通过类型 `6` 实时推送到 ESP32。
        *   生成的文字同时送入 TTS (讯飞)，参数 `aue=lame`, `sfl=1`。
        *   TTS 生成的 MP3 音频流通过类型 `7` 实时推送到 ESP32。
        *   服务器将接收到的音频保存为 WAV 文件 (在 `media/recordings/client_upload` 目录)。
        *   服务器将生成的 TTS 回复保存为 MP3 文件 (在 `media/recordings/server_reply` 目录)。
    *   **播放**:
        *   ESP32 收到类型 `7` 数据，通过 MP3 解码器解码，并通过 I2S (ES8388) 播放。

## 5. 常见问题排查 (Troubleshooting)

### 5.1 "I2S port 0 has not installed" 或 "I2S read RX mode is not enabled"
*   **原因**: I2S 驱动在播放和录音之间频繁卸载/重装，导致状态不同步。
*   **解决**: 代码已更新为使用 `i2s_manager` 进行**全双工 (Full Duplex)** 初始化。I2S 驱动只在启动时初始化一次，不再卸载。

### 5.2 按键无反应
*   **原因**: 默认配置的是 GPIO 0 (BOOT 键)。如果您的板子使用其他 GPIO 或 IO 扩展芯片，需要修改 `main.c` 中的 `button_task`。
*   **调试**: 查看串口日志，按下按键时是否有 `GPIO 0` 的电平变化日志。

### 5.3 TCP 连接频繁断开
*   **原因**: 网络不稳定或服务器处理超时。
*   **解决**: 代码中增加了断线重连机制 (Watchdog 类似)。如果连接断开，ESP32 会自动重启网络栈。

### 5.4 录音文件在哪里？
*   **ESP32 本地**: 使用工具 (如 `esp-idf-spiffs-upload` 的逆操作或自定义命令) 读取 SPIFFS 分区，文件名为 `rec_0.wav` 到 `rec_4.wav`。
*   **服务器端**: 存放在后端项目的 `media/recordings/client_upload/` 目录下。

### 5.5 无法编译?
*   确保将 `luyinji_esp32` 的功能代码完整复制到了 `lyj_esp32` (已完成)。
*   确保安装了 ESP-IDF v5.x 环境。
*   如果遇到 `Opus` 相关错误，请检查 `components/opus` 是否完整。

## 6. 目录结构说明 (lyj_esp32)

*   `main/`: 主程序代码
    *   `main.c`: 业务逻辑、按键、LED、SPIFFS。
    *   `audio/`: 音频驱动 (Recorder, Player, ES8388, I2S Manager)。
    *   `network/`: TCP 客户端实现。
    *   `include/`: 头文件。
*   `components/`: 第三方库 (Opus, MP3 Decoder)。
*   `partitions.csv`: 分区表 (包含 SPIFFS)。
