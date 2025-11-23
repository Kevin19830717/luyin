#!/usr/bin/env python3
"""
ESP32 API测试脚本
用于测试后端API是否正常工作
"""

import requests
import json
import time
import socket
import threading
import wave
import struct
import numpy as np
import time

# 服务器配置
SERVER_HOST = "10.161.105.29"
HTTP_PORT = 8000
TCP_PORT = 8000
BASE_URL = f"http://{SERVER_HOST}:{HTTP_PORT}"

def test_audio_stream_api():
    """测试音频流API"""
    print("\n=== 测试音频流API ===")

    # 生成测试音频数据 (1秒的16kHz 16位单声道PCM数据)
    sample_rate = 16000
    duration = 1.0  # 1秒
    frequency = 440  # A4音符

    # 生成正弦波
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    audio_data = np.sin(frequency * 2 * np.pi * t)

    # 转换为16位整数PCM数据
    audio_data = (audio_data * 32767).astype(np.int16)

    # 转换为字节数据
    pcm_bytes = audio_data.tobytes()

    # 发送到服务器
    url = f"{BASE_URL}/api/esp32/audio-stream/?format=pcm&sample_rate={sample_rate}&channels=1&conversation_id=test123"

    try:
        response = requests.post(url, data=pcm_bytes, headers={'Content-Type': 'application/octet-stream'})
        print(f"请求URL: {url}")
        print(f"响应状态码: {response.status_code}")
        print(f"响应内容: {response.json()}")
        return response.status_code == 200
    except Exception as e:
        print(f"请求失败: {e}")
        return False

def test_ai_chat_api():
    """测试AI对话API"""
    print("\n=== 测试AI对话API ===")

    data = {
        "text": "你好，请介绍一下你自己",
        "conversation_id": "test_chat_001"
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/esp32/ai-chat/",
            json=data,
            headers={'Content-Type': 'application/json'}
        )
        print(f"响应状态码: {response.status_code}")
        print(f"响应内容: {response.json()}")
        return response.status_code == 200
    except Exception as e:
        print(f"请求失败: {e}")
        return False

def test_tcp_connection():
    """测试TCP连接"""
    print("\n=== 测试TCP连接 ===")

    try:
        # 连接到TCP服务器
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((SERVER_HOST, TCP_PORT))
        print(f"TCP连接成功: {SERVER_HOST}:{TCP_PORT}")

        # 发送设备注册消息 (消息类型1)
        register_data = {
            "device_id": "test_device_001",
            "device_info": {
                "firmware_version": "1.0.0",
                "board_type": "ESP32-S3-Test"
            }
        }
        register_json = json.dumps(register_data, ensure_ascii=False).encode('utf-8')
        register_length = struct.pack('>I', len(register_json))
        sock.send(register_length + b'\x01' + register_json)  # 类型1: 注册

        # 接收响应
        response_header = sock.recv(5)
        if len(response_header) == 5:
            resp_length = struct.unpack('>I', response_header[:4])[0]
            resp_type = response_header[4]

            if resp_length > 0:
                response_data = b''
                while len(response_data) < resp_length:
                    chunk = sock.recv(min(4096, resp_length - len(response_data)))
                    if not chunk:
                        break
                    response_data += chunk

                if len(response_data) == resp_length:
                    response = json.loads(response_data.decode('utf-8'))
                    print(f"收到注册响应: {response}")

        # 发送心跳消息 (消息类型4)
        time.sleep(1)
        heartbeat_data = {"timestamp": time.time()}
        heartbeat_json = json.dumps(heartbeat_data, ensure_ascii=False).encode('utf-8')
        heartbeat_length = struct.pack('>I', len(heartbeat_json))
        sock.send(heartbeat_length + b'\x04' + heartbeat_json)  # 类型4: 心跳

        # 接收心跳响应
        response_header = sock.recv(5)
        if len(response_header) == 5:
            resp_length = struct.unpack('>I', response_header[:4])[0]
            resp_type = response_header[4]

            if resp_length > 0:
                response_data = b''
                while len(response_data) < resp_length:
                    chunk = sock.recv(min(4096, resp_length - len(response_data)))
                    if not chunk:
                        break
                    response_data += chunk

                if len(response_data) == resp_length:
                    response = json.loads(response_data.decode('utf-8'))
                    print(f"收到心跳响应: {response}")

        # 关闭连接
        sock.close()
        print("TCP连接测试完成")
        return True

    except Exception as e:
        print(f"TCP测试失败: {e}")
        return False

def test_stream_chat_api():
    """测试流式对话API"""
    print("\n=== 测试流式对话API ===")

    try:
        params = {
            "text": "琵琶行",
            "conversation_id": "test_stream_001"
        }

        response = requests.get(
            f"{BASE_URL}/api/esp32/stream-chat/",
            params=params,
            stream=True
        )

        print(f"响应状态码: {response.status_code}")

        if response.status_code == 200:
            print("流式响应内容:")
            for line in response.iter_lines():
                if line:
                    line_str = line.decode('utf-8')
                    if line_str.startswith('data: '):
                        try:
                            data = json.loads(line_str[6:])  # 去掉'data: '前缀
                            if 'type' in data:
                                if data['type'] == 'content':
                                    print(data.get('content', ''), end='', flush=True)
                                elif data['type'] == 'end':
                                    print("\n[流式对话结束]")
                                    break
                                elif data['type'] == 'error':
                                    print(f"\n[错误] {data.get('error', '未知错误')}")
                                    break
                        except json.JSONDecodeError:
                            pass
            return True
        else:
            print(f"请求失败: {response.text}")
            return False

    except Exception as e:
        print(f"流式对话测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("ESP32智能对话机器人后端API测试")
    print("=" * 50)

    # 等待服务器启动
    print("等待服务器启动...")
    time.sleep(2)

    test_results = []

    # 测试各个API
    test_results.append(("音频流API", test_audio_stream_api()))
    test_results.append(("AI对话API", test_ai_chat_api()))
    test_results.append(("TCP连接", test_tcp_connection()))
    test_results.append(("流式对话API", test_stream_chat_api()))

    # 输出测试结果
    print("\n" + "=" * 50)
    print("测试结果汇总:")

    all_passed = True
    for test_name, result in test_results:
        status = "[通过]" if result else "[失败]"
        print(f"{test_name}: {status}")
        if not result:
            all_passed = False

    print("\n" + "=" * 50)
    if all_passed:
        print("所有测试通过！ESP32后端已准备就绪。")
    else:
        print("部分测试失败，请检查服务器配置。")

    print("\n使用提示:")
    print("- 确保Django服务器正在运行 (python manage.py runserver_with_tcp)")
    print("- ESP32可以直接使用HTTP API或TCP连接")
    print("- PCM格式是推荐的音频传输格式")
    print("- 对话上下文会自动管理，无需手动处理")
    print("- TCP服务器默认运行在8888端口")
    print("- 可以通过 http://127.0.0.1:7777/chat/ 访问聊天界面")

if __name__ == "__main__":
    main()
