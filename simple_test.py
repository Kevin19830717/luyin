#!/usr/bin/env python3
"""
简单的TCP客户端测试
"""

import socket
import struct
import json
import time

def test_text_message():
    """测试纯文字消息"""
    print("=== 测试纯文字消息 ===")

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect(('10.161.105.29', 8000))
        print("连接成功")

        # 发送文字消息
        message = "Hello ESP32 Test"
        message_data = message.encode('utf-8')
        message_length = len(message_data)

        header = struct.pack('>I', message_length) + b'\x03'
        sock.send(header + message_data)
        print(f"发送文字消息: {message}")

        # 接收响应
        response_header = sock.recv(5)
        if len(response_header) == 5:
            resp_length = struct.unpack('>I', response_header[:4])[0]
            resp_type = response_header[4]

            if resp_length > 0:
                response_data = sock.recv(resp_length)
                response = json.loads(response_data.decode('utf-8'))
                print(f"收到响应: {response}")

        sock.close()
        print("测试完成")

    except Exception as e:
        print(f"测试失败: {e}")

if __name__ == "__main__":
    test_text_message()
