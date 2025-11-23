# ESP32-S3 智能对话机器人后端

基于Django的录音机AI助手项目修改而成的ESP32智能对话机器人后端系统。

## 🎯 功能特性

### 核心功能
- **实时音频流处理**: 支持PCM、OPUS等多种音频格式
- **语音识别**: 集成Whisper AI，支持中文语音转文字
- **智能对话**: 基于智谱AI的流式对话响应
- **WebSocket通信**: 实时双向通信，支持流式数据传输
- **设备管理**: ESP32设备注册、心跳检测、连接状态监控
- **对话上下文**: 智能对话上下文管理，支持连续对话
- **错误恢复**: 网络重连、错误处理、流量限制

### 技术特点
- **异步处理**: 基于Django Channels的异步WebSocket通信
- **流式响应**: AI回答实时流式输出，提升响应速度
- **缓存优化**: 使用Redis缓存对话上下文和设备状态
- **多格式支持**: 灵活的音频格式处理（PCM、OPUS、WAV等）
- **生产就绪**: 完整的错误处理、日志记录、性能监控

## 📋 系统架构

```
ESP32-S3 (客户端)
    ↓ (WebSocket/HTTP)
Django后端服务器
├── 音频处理服务 (AudioService)
│   ├── PCM流处理
│   ├── OPUS解码
│   └── Whisper语音识别
├── AI对话服务 (AIService)
│   └── 智谱AI GLM-4-Flash
├── 对话上下文服务 (ConversationService)
│   └── 智能上下文管理
├── ESP32设备管理 (ESP32ConnectionManager)
│   ├── 设备注册
│   ├── 心跳监控
│   └── 连接状态
└── 错误处理 (ESP32ErrorHandler)
    ├── 错误统计
    └── 流量限制
```

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境

```python
# settings.py 中的配置
ZHIPUAI_API_KEY = "your_zhipu_api_key"
ALLOWED_HOSTS = ['*']  # 生产环境请设置具体IP
```

### 3. 数据库迁移

```bash
python manage.py migrate
```

### 4. 启动服务器

```bash
python manage.py runserver 0.0.0.0:8000
```

## 📡 API 接口

### HTTP API

#### 1. 音频流处理
```http
POST /api/esp32/audio-stream/?format=pcm&sample_rate=16000&channels=1&conversation_id=xxx
Content-Type: application/octet-stream

[原始PCM音频数据]
```

**响应:**
```json
{
    "success": true,
    "text": "识别出的文字内容",
    "conversation_id": "对话ID"
}
```

#### 2. AI对话
```http
POST /api/esp32/ai-chat/
Content-Type: application/json

{
    "text": "用户输入的文字",
    "conversation_id": "对话ID（可选）"
}
```

#### 3. 流式对话
```http
GET /api/esp32/stream-chat/?text=用户输入&conversation_id=xxx
```

### WebSocket API

#### 连接地址
```
ws://your-server:8000/ws/esp32/
```

#### 消息格式

**设备注册:**
```json
{
    "type": "register_device",
    "device_id": "esp32_001",
    "device_info": {
        "firmware_version": "1.0.0",
        "board_type": "ESP32-S3"
    }
}
```

**心跳:**
```json
{
    "type": "heartbeat"
}
```

**音频数据:**
```json
{
    "type": "audio_data",
    "audio_data": "base64编码的音频数据",
    "format": "pcm",
    "sample_rate": 16000,
    "channels": 1,
    "conversation_id": "对话ID"
}
```

**聊天请求:**
```json
{
    "type": "chat_request",
    "text": "用户输入的文字",
    "conversation_id": "对话ID"
}
```

## 🔧 ESP32客户端配置

### 硬件要求
- ESP32-S3开发板
- I2S麦克风模块（如INMP441）
- WiFi连接

### 音频配置
```cpp
#define SAMPLE_RATE 16000      // 采样率
#define BITS_PER_SAMPLE 16     // 位深度
#define CHANNELS 1            // 单声道
#define BUFFER_SIZE 1024      // 缓冲区大小
```

### 引脚配置
```cpp
#define I2S_WS 15   // 字选择
#define I2S_SD 13   // 数据输入
#define I2S_SCK 14  // 串行时钟
```

## 🎵 音频格式支持

### 支持的输入格式
- **PCM**: 16位有符号整数，单声道/立体声
- **OPUS**: 压缩音频格式，适合网络传输
- **WAV**: 标准WAV文件格式

### 推荐配置
- **采样率**: 16000Hz (最佳语音识别效果)
- **位深度**: 16位
- **声道**: 单声道
- **缓冲区**: 256ms音频数据包

## 🤖 AI对话配置

### 智谱AI配置
```python
ZHIPUAI_API_KEY = "your_api_key_here"
```

### 对话特性
- **流式响应**: 实时输出，提升用户体验
- **上下文记忆**: 支持多轮连续对话
- **智能纠错**: 语音识别结果优化
- **中文优化**: 专门针对中文对话优化

## 📊 监控和调试

### 服务器日志
```
[ESP32音频流] 格式: pcm, 采样率: 16000, 通道: 1, 大小: 4096 bytes
[语音转文字结果] 你好，这是一个测试
[ESP32 AI对话] 对话ID: abc123, 用户输入: 你好
[AI响应] 你好！很高兴与你对话。
```

### 设备状态监控
- 设备在线状态
- 心跳检测间隔
- 错误统计
- 重连次数

## 🔄 网络重连机制

### 自动重连策略
1. **检测断开**: WebSocket连接断开时触发
2. **延迟重连**: 5秒后开始重连尝试
3. **指数退避**: 重连失败时增加等待时间
4. **最大重试**: 最多重试5次，避免无限重连

### 心跳机制
- **间隔**: 25秒发送一次心跳
- **超时**: 30秒未收到心跳视为离线
- **自动恢复**: 心跳超时后触发重连

## 🛠️ 故障排除

### 常见问题

#### 1. WebSocket连接失败
- 检查服务器地址和端口
- 确认防火墙设置
- 查看网络连接状态

#### 2. 语音识别失败
- 检查音频格式和采样率
- 确认麦克风硬件正常
- 查看音频数据是否正确传输

#### 3. AI响应慢
- 检查网络连接质量
- 确认智谱AI API密钥有效
- 查看服务器负载情况

#### 4. 设备离线
- 检查ESP32电源和WiFi连接
- 查看设备心跳日志
- 确认服务器防火墙设置

### 调试模式
```python
# settings.py
DEBUG = True
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'app01': {
            'handlers': ['console'],
            'level': 'DEBUG',
        },
    },
}
```

## 📈 性能优化

### 服务器优化
- **异步处理**: 使用异步视图处理并发请求
- **缓存策略**: 对话上下文和设备状态缓存
- **连接池**: 数据库连接池优化
- **负载均衡**: 支持多服务器部署

### ESP32优化
- **音频缓冲**: 分块传输，减少延迟
- **压缩传输**: 使用OPUS压缩音频数据
- **智能重连**: 避免频繁重连请求
- **内存管理**: 优化内存使用，避免泄漏

## 🔒 安全考虑

### 数据传输
- WebSocket通信加密（生产环境建议使用WSS）
- 音频数据传输安全
- API密钥保护

### 访问控制
- 设备注册验证
- 请求频率限制
- 错误次数监控

### 隐私保护
- 音频数据不持久化存储
- 对话上下文及时清理
- 用户数据隔离

## 🚀 生产部署

### 服务器配置
```bash
# 使用Gunicorn + Daphne
pip install gunicorn daphne

# 启动Daphne (WebSocket)
daphne -b 0.0.0.0 -p 8000 luyinji.asgi:application

# 启动Gunicorn (HTTP)
gunicorn --bind 0.0.0.0:8001 luyinji.wsgi:application
```

### Nginx反向代理
```nginx
upstream websocket_backend {
    ip_hash;
    server 127.0.0.1:8000;
}

upstream http_backend {
    server 127.0.0.1:8001;
}

server {
    listen 80;
    server_name your-domain.com;

    location /ws/ {
        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location / {
        proxy_pass http://http_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## 📞 支持与反馈

如有问题或建议，请：
1. 查看服务器日志
2. 检查ESP32串口输出
3. 确认网络连接状态
4. 查看API文档

## 📝 更新日志

### v1.0.0
- 初始版本发布
- 支持基础语音识别和AI对话
- WebSocket实时通信
- ESP32设备管理

---

**注意**: 这是一个开发版本，请在测试环境充分验证后再部署到生产环境。
