#!/usr/bin/env python3
"""
快速测试TCP服务器
"""

import socket
import struct
import sys

def test_text_message():
    """测试发送文字消息"""
    server_ip = '10.161.105.29'  # TCP服务器地址
    server_port = 8888           # TCP服务器端口

    print("=" * 60)
    print("ESP32 TCP服务器连接测试")
    print(f"目标服务器: {server_ip}:{server_port}")
    print("注意: TCP服务器在8888端口，HTTP服务器在8000端口")
    print("=" * 60)

    print(f"\n正在连接到TCP服务器: {server_ip}:{server_port}")

    try:
        # 尝试连接
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5.0)  # 5秒超时
        sock.connect((server_ip, server_port))
        print("TCP连接成功!")
        print("如果服务器正常，应该在服务器终端看到连接信息")

        # 发送文字消息
        message = "Hello ESP32 Test"
        message_data = message.encode('utf-8')
        message_length = len(message_data)

        print(f"\n正在发送文字消息: '{message}'")
        header = struct.pack('>I', message_length) + b'\x03'
        sock.send(header + message_data)
        print("消息发送完成")
        print("如果服务器正常，应该在服务器终端看到接收信息")

        # 接收响应
        print("\n等待服务器响应...")
        try:
            response_header = sock.recv(5)
            if len(response_header) == 5:
                resp_length = struct.unpack('>I', response_header[:4])[0]
                resp_type = response_header[4]
                print(f"收到响应头 - 类型:{resp_type}, 长度:{resp_length}")

                if resp_length > 0:
                    response_data = sock.recv(resp_length)
                    print(f"收到服务器响应: {response_data.decode('utf-8', errors='ignore')}")
                else:
                    print("收到服务器响应: 空响应")
            else:
                print("接收响应头失败")
                return False
        except socket.timeout:
            print("接收响应超时 - 服务器可能没有响应")
            return False

        sock.close()
        print("\n测试完成 - 连接已关闭")
        print("=" * 60)
        return True

    except ConnectionRefusedError:
        print(f"\n连接失败: 无法连接到 {server_ip}:{server_port}")
        print("请检查:")
        print("1. TCP服务器是否已启动 (python test_tcp_server.py)")
        print("2. 端口是否正确 (应该是8888，不是8000)")
        print("3. 防火墙设置")
        return False
    except socket.timeout:
        print(f"\n连接超时: {server_ip}:{server_port}")
        print("服务器可能没有响应")
        return False
    except Exception as e:
        print(f"\n测试失败: {e}")
        return False

if __name__ == "__main__":
    print("=== ESP32 TCP服务器快速测试 ===")
    success = test_text_message()
    print("\n" + "="*40)
    if success:
        print("测试结果: 成功")
        sys.exit(0)
    else:
        print("测试结果: 失败")
        sys.exit(1)
