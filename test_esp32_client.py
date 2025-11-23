#!/usr/bin/env python3
"""
ESP32客户端测试脚本
模拟ESP32向TCP服务器发送消息
"""

import socket
import struct
import json
import time
import os

def send_text_message(sock, message):
    """发送纯文字消息 (类型3)"""
    print(f"发送文字消息: '{message}'")
    message_data = message.encode('utf-8')
    message_length = len(message_data)

    # 构建消息头 (4字节长度 + 1字节类型)
    header = struct.pack('>I', message_length) + b'\x03'

    # 发送消息
    sock.send(header + message_data)
    print("文字消息发送完成")

def send_opus_audio(sock, opus_file_path):
    """发送OPUS音频文件 (类型2)"""
    if not os.path.exists(opus_file_path):
        print(f"❌ OPUS文件不存在: {opus_file_path}")
        return

    print(f"🎵 发送OPUS音频文件: {opus_file_path}")

    # 读取OPUS文件
    with open(opus_file_path, 'rb') as f:
        opus_data = f.read()

    # 构建音频数据头 (采样率4字节 + 通道数4字节 + 格式长度1字节 + 格式字符串 + 音频数据)
    sample_rate = 16000  # 16kHz
    channels = 1  # 单声道
    format_type = "opus"
    format_bytes = format_type.encode('utf-8')
    format_len = len(format_bytes)

    # 构建数据包
    header = struct.pack('>I', sample_rate)  # 采样率
    header += struct.pack('>I', channels)   # 通道数
    header += bytes([format_len])          # 格式长度
    header += format_bytes                  # 格式字符串

    audio_packet = header + opus_data
    packet_length = len(audio_packet)

    # 构建消息头 (4字节长度 + 1字节类型)
    message_header = struct.pack('>I', packet_length) + b'\x02'

    # 发送消息
    sock.send(message_header + audio_packet)
    print(f"✅ OPUS音频发送完成，大小: {len(opus_data)} bytes")

def send_device_registration(sock):
    """发送设备注册消息 (类型1)"""
    print("🔗 发送设备注册消息")

    device_info = {
        "device_id": "esp32_test_001",
        "device_info": {
            "firmware_version": "1.0.0",
            "board_type": "ESP32-S3-Test"
        }
    }

    json_data = json.dumps(device_info, ensure_ascii=False).encode('utf-8')
    message_length = len(json_data)

    # 构建消息头 (4字节长度 + 1字节类型)
    header = struct.pack('>I', message_length) + b'\x01'

    # 发送消息
    sock.send(header + json_data)
    print("✅ 设备注册消息发送完成")

def send_heartbeat(sock):
    """发送心跳包 (类型4)"""
    print("💓 发送心跳包")

    heartbeat_data = {"timestamp": time.time()}
    json_data = json.dumps(heartbeat_data, ensure_ascii=False).encode('utf-8')
    message_length = len(json_data)

    # 构建消息头 (4字节长度 + 1字节类型)
    header = struct.pack('>I', message_length) + b'\x04'

    # 发送消息
    sock.send(header + json_data)
    print("✅ 心跳包发送完成")

def receive_response(sock):
    """接收服务器响应"""
    try:
        # 接收消息头
        header = sock.recv(5)
        if len(header) != 5:
            print("❌ 接收消息头失败")
            return None

        msg_length = struct.unpack('>I', header[:4])[0]
        msg_type = header[4]

        # 接收消息体
        if msg_length > 0:
            data = b''
            while len(data) < msg_length:
                chunk = sock.recv(min(4096, msg_length - len(data)))
                if not chunk:
                    break
                data += chunk

            if len(data) == msg_length:
                response = json.loads(data.decode('utf-8'))
                print(f"📥 收到服务器响应 (类型{msg_type}): {response}")
                return response
            else:
                print("❌ 接收消息体失败")
                return None
        else:
            print(f"📥 收到服务器响应 (类型{msg_type}): 空消息")
            return {}

    except Exception as e:
        print(f"❌ 接收响应失败: {e}")
        return None

def test_esp32_client():
    """测试ESP32客户端功能"""
    print("=== ESP32客户端测试 ===")

    try:
        # 连接到TCP服务器
        print("TCP客户端: 连接到服务器 127.0.0.1:8888...")
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect(('127.0.0.1', 8888))
        print("TCP客户端: 连接成功")

        # 测试1: 设备注册
        print("\n" + "="*50)
        print("测试1: 设备注册")
        send_device_registration(sock)
        response = receive_response(sock)

        time.sleep(1)

        # 测试2: 发送纯文字消息
        print("\n" + "="*50)
        print("测试2: 发送纯文字消息")
        test_messages = [
            "Hello ESP32",
            "你好单片机",
            "123456789",
            "测试消息"
        ]

        for msg in test_messages:
            send_text_message(sock, msg)
            response = receive_response(sock)
            time.sleep(0.5)

        # 测试3: 发送心跳包
        print("\n" + "="*50)
        print("测试3: 发送心跳包")
        send_heartbeat(sock)
        response = receive_response(sock)

        # 测试4: 如果有OPUS文件，发送音频
        opus_test_files = [
            "test_audio.opus",
            "output.opus",
            "audio_sample.opus"
        ]

        opus_sent = False
        for opus_file in opus_test_files:
            if os.path.exists(opus_file):
                print("\n" + "="*50)
                print(f"测试4: 发送OPUS音频文件 {opus_file}")
                send_opus_audio(sock, opus_file)
                response = receive_response(sock)
                opus_sent = True
                break

        if not opus_sent:
            print("\n" + "="*50)
            print("⚠️ 没有找到OPUS测试文件，跳过音频测试")
            print("💡 您可以创建以下文件之一进行音频测试:")
            for f in opus_test_files:
                print(f"   • {f}")

        # 等待一段时间观察服务器日志
        print("\n" + "="*50)
        print("⏳ 等待5秒观察服务器响应...")
        time.sleep(5)

        # 关闭连接
        print("🔌 关闭TCP连接")
        sock.close()
        print("✅ 测试完成")

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_esp32_client()
