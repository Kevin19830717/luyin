# WAV转OPUS转换脚本

## 📋 功能说明

`wav_to_opus.py` 是一个专门用于将WAV音频文件转换为OPUS格式的Python脚本。

## 🎵 转换特性

- **高质量编码**: 使用libopus编码器，语音优化设置
- **自动格式转换**: 自动将多声道、不同采样率转换为单声道16kHz
- **高压缩比**: 原始WAV文件通常可压缩到原来的4%大小
- **FFmpeg集成**: 使用项目自带的FFmpeg进行转换

## 🚀 使用方法

### 方法1: 使用默认文件
```bash
python wav_to_opus.py
```
默认转换 `received_files/received_录音.wav` → `received_files/received_录音.opus`

### 方法2: 指定输入输出文件
```bash
python wav_to_opus.py input.wav output.opus
```

### 方法3: 转换其他文件
```python
from wav_to_opus import WavToOpusConverter

converter = WavToOpusConverter()
success = converter.convert_wav_to_opus("input.wav", "output.opus")
```

## ⚙️ 编码参数

- **采样率**: 16kHz (语音通信标准)
- **声道数**: 1 (单声道)
- **比特率**: 64kbps (VBR可变比特率)
- **应用类型**: audio (语音应用)
- **压缩级别**: 10 (最高质量)
- **帧时长**: 60ms

## 📊 转换结果示例

**输入**: received_录音.wav
- 时长: 7.43秒
- 采样率: 48000Hz
- 声道: 2 (立体声)
- 大小: ~1.3MB

**输出**: received_录音.opus
- 时长: 7.43秒
- 采样率: 16000Hz
- 声道: 1 (单声道)
- 大小: 54KB
- **压缩比: 4%**

## 🔧 依赖要求

- **Python**: 3.6+
- **FFmpeg**: 项目已包含 (ffmpeg-master-latest-win64-gpl-shared)
- **操作系统**: Windows/Linux/macOS

## 🎯 ESP32集成

转换后的OPUS文件可以直接用于ESP32项目的音频传输：

```cpp
// ESP32发送OPUS音频的示例
uint8_t msg_type = 2; // 音频消息类型
// 发送协议头 + OPUS数据
```

## 📝 技术细节

### 协议头格式
```
[4字节长度][1字节类型][音频数据]
```

- **长度**: OPUS数据总长度 (大端格式)
- **类型**: 2 = OPUS音频
- **数据**: 采样率(4) + 声道数(4) + 格式长度(1) + 格式字符串 + OPUS数据

### FFmpeg命令示例
```bash
ffmpeg -y -i input.wav -c:a libopus -application audio -b:a 64k -vbr on -compression_level 10 -ar 16000 -ac 1 output.opus
```

## ✅ 验证成功

脚本已测试通过，可以成功将WAV文件转换为高质量的OPUS格式，适用于语音通信应用。
