# ESP32-S3 音频串口传输系统与自定义Bootloader

本项目包含两个主要部分：
1. 基于 **ESP32-S3** + **ES8388** 音频芯片的双向语音传输系统
2. 为ESP32-S3设计的自定义bootloader，具有固件升级和恢复功能

---

## 🎧 音频串口传输系统

基于ESP32-S3 + ES8388音频芯片的双向语音传输系统，通过串口实现PC与开发板之间的音频数据交换。

### ✨ 功能特性

| 功能 | 说明 |
|------|------|
| 🎙️ **录音** | 麦克风采集 → ESP32 → 串口 → PC 保存 WAV |
| 🔊 **播放 WAV** | PC → 串口 → ESP32 → 喇叭播放 |
| 🎵 **播放 MP3** | PC → 串口 → ESP32 硬件解码 → 喇叭播放 |
| 🎛️ **按键控制** | KEY0 开始/停止录音，KEY1 返回空闲 |
| 💡 **LED 指示** | 空闲(灭) / 录音(亮) / 播放(闪烁) |

### 🎵 音频参数

| 参数 | 录音 | 播放 (PCM) | 播放 (MP3) |
|------|------|------------|------------|
| 采样率 | 32 kHz | 16 kHz | 自适应 |
| 位宽 | 16 bit | 16 bit | 16 bit |
| 声道 | 单声道 | 单声道→立体声 | 自适应 |
| 串口波特率 | 230400 bps | 230400 bps | 230400 bps |

---

## 🔁 自定义Bootloader

为ESP32-S3设计的自定义bootloader，具有固件升级、恢复模式和安全启动功能。

### ✨ Bootloader功能特性

| 功能 | 说明 |
|------|------|
| 🔁 **自动启动** | 自动检测并启动主应用程序 |
| 📡 **UART升级** | 通过UART接口进行固件升级 |
| 🛡️ **安全检查** | 验证应用程序镜像完整性 |
| 🔄 **恢复模式** | 多次启动失败后进入恢复模式 |
| 🏭 **工厂重置** | 恢复出厂设置功能 |
| ⚡ **快速启动** | 优化的启动流程 |

---

## 🔧 硬件配置

### 开发板
- **主控**: ESP32-S3
- **音频芯片**: ES8388 (I2S 接口)
- **IO 扩展**: XL9555

### 引脚定义

| 功能 | GPIO | 说明 |
|------|------|------|
| I2S_MCLK | 3 | 主时钟 |
| I2S_BCK | 46 | 位时钟 |
| I2S_WS | 9 | 帧同步 |
| I2S_DO | 10 | 数据输出 (播放) |
| I2S_DI | 14 | 数据输入 (录音) |
| UART1_TX | 17 | 音频串口发送 |
| UART1_RX | 18 | 音频串口接收 |
| LED | 1 | 状态指示 |
| BOOT | 0 | 按键，用于进入bootloader模式 |

> ⚠️ **注意**: UART0 用于日志输出，音频传输使用 **UART1** (GPIO17/18)

---

## 🚀 快速开始

### 1. 编译烧录

```bash
# 设置目标芯片
idf.py set-target esp32s3

# 编译主应用程序
idf.py build

# 编译bootloader（单独编译）
cd bootloader
idf.py build

# 烧录整个项目（包括bootloader）
cd ..
idf.py -p COM11 flash monitor

# 单独烧录bootloader
idf.py -p COM11 flash-bootloader
```

### 2. 进入Bootloader模式

- 按住开发板上的BOOT按键
- 重新上电或按复位键
- 系统将进入bootloader的UART升级模式

### 3. PC 端工具

安装依赖:
```bash
pip install pyserial pydub
```

使用示例:
```bash
# 监听模式 - 按开发板 KEY0 开始/停止录音
python tools/audio_tool.py COM9 listen -o recording.wav

# 播放 WAV 文件
python tools/audio_tool.py COM9 play audio.wav

# 播放 MP3 文件 (ESP32 硬件解码)
python tools/audio_tool.py COM9 play input.mp3
```

---

## 📁 项目结构

```
├── main/                       # 音频传输主应用程序
│   └── main.c                  # 音频串口传输程序入口
├── bootloader/                 # 自定义bootloader
│   ├── main.c                  # bootloader主程序
│   ├── CMakeLists.txt          # bootloader构建配置
│   ├── bootloader.ld           # bootloader链接器脚本
│   ├── sections.ld             # bootloader段定义
│   └── README.md               # bootloader说明文档
├── components/BSP/
│   ├── ES8388/                 # 音频编解码器驱动
│   ├── I2S/                    # I2S 音频接口
│   ├── IIC/                    # I2C 通信
│   ├── KEY/                    # 按键驱动
│   ├── LED/                    # LED 控制
│   ├── UART_AUDIO/             # 串口音频模块
│   │   ├── uart_audio.c/h      # 协议处理 & 录音/播放
│   │   └── mp3_decoder.c/h     # MP3 解码封装
│   └── XL9555/                 # IO 扩展芯片
├── tools/
│   └── audio_tool.py           # PC 端命令行工具
└── managed_components/
    └── espressif__esp_audio_codec/  # MP3 解码库
```

---

## 📡 通信协议

### 音频传输协议

```
| 帧头 (2B) | 命令 (1B) | 长度 (2B) | 数据 (NB) | 校验 (1B) |
| 0xAA 0x55 |    CMD    | LEN_L/H   |   DATA    |    XOR    |
```

### Bootloader升级协议

```
| 帧头 (2B) | 命令 (1B) | 长度 (2B) | 数据 (NB) | 校验 (1B) |
| 0xAA 0x55 |    CMD    | LEN_L/H   |   DATA    |    XOR    |
```

---

## 📄 License

MIT License © 2025