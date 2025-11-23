#!/usr/bin/env python3
"""
交互式TCP客户端
连接到ESP32服务器，发送用户输入的文字消息
服务器地址: 10.161.105.29:8000 (注意: 8000是HTTP端口，TCP服务器通常在8888端口)
"""

import socket
import struct
import json
import sys
import time

def send_text_message(sock, message):
    """发送纯文字消息 (类型3)"""
    try:
        message_data = message.encode('utf-8')
        message_length = len(message_data)

        # 构建消息头 (4字节长度 + 1字节类型)
        header = struct.pack('>I', message_length) + b'\x03'

        # 发送消息
        sock.send(header + message_data)
        print(f"发送成功: '{message}' ({message_length}字节)")

        # 接收服务器响应
        receive_response(sock)

        return True
    except Exception as e:
        print(f"发送失败: {e}")
        return False

def receive_response(sock):
    """接收服务器响应"""
    try:
        # 设置超时时间，避免一直等待
        sock.settimeout(5.0)

        # 接收消息头
        header = sock.recv(5)
        if len(header) != 5:
            print("接收响应头失败")
            return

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
                try:
                    response = json.loads(data.decode('utf-8'))
                    print(f"服务器响应: {response}")
                except json.JSONDecodeError:
                    print(f"收到原始数据: {data.decode('utf-8', errors='ignore')}")
            else:
                print("接收响应体失败")
        else:
            print(f"收到空响应 (类型{msg_type})")

        # 恢复阻塞模式
        sock.settimeout(None)

    except socket.timeout:
        print("接收响应超时")
    except Exception as e:
        print(f"接收响应失败: {e}")

def interactive_client(server_ip, server_port):
    """交互式TCP客户端"""
    print(f"=== ESP32 TCP客户端 ===")
    print(f"目标服务器: {server_ip}:{server_port}")
    print("输入 'quit' 或 'exit' 退出")
    print("输入 'help' 查看帮助")
    print("-" * 50)

    try:
        # 创建TCP连接
        print("正在连接服务器...")
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((server_ip, server_port))
        print("连接成功!")

        while True:
            try:
                # 获取用户输入
                user_input = input("\n请输入要发送的消息: ").strip()

                if not user_input:
                    continue

                # 处理特殊命令
                if user_input.lower() in ['quit', 'exit', 'q']:
                    print("正在退出...")
                    break
                elif user_input.lower() == 'help':
                    print_help()
                    continue
                elif user_input.lower() == 'ping':
                    send_text_message(sock, "ping")
                    continue

                # 发送用户输入的文字消息
                send_text_message(sock, user_input)

            except KeyboardInterrupt:
                print("\n收到中断信号，正在退出...")
                break
            except Exception as e:
                print(f"输入处理错误: {e}")
                continue

        # 关闭连接
        sock.close()
        print("连接已关闭")

    except ConnectionRefusedError:
        print(f"连接失败: 无法连接到 {server_ip}:{server_port}")
        print("请检查:")
        print("1. 服务器是否已启动")
        print("2. IP地址和端口是否正确")
        print("3. 防火墙设置")
    except Exception as e:
        print(f"连接错误: {e}")

def print_help():
    """显示帮助信息"""
    print("\n=== 帮助信息 ===")
    print("命令说明:")
    print("  help    - 显示此帮助信息")
    print("  ping    - 发送ping测试消息")
    print("  quit/exit/q - 退出程序")
    print("  [任意文字] - 发送文字消息给服务器")
    print("\n消息协议:")
    print("  类型3: 纯文字消息")
    print("  服务器会将收到的文字直接打印到终端")

def main():
    """主函数"""
    # 默认服务器配置
    default_ip = "10.161.105.29"
    default_port = 8888  # 注意: 这个可能是HTTP端口，TCP服务器可能在8888

    # 检查命令行参数
    if len(sys.argv) >= 2:
        server_ip = sys.argv[1]
    else:
        server_ip = default_ip

    if len(sys.argv) >= 3:
        try:
            server_port = int(sys.argv[2])
        except ValueError:
            print(f"无效的端口号: {sys.argv[2]}")
            return
    else:
        server_port = default_port

    # 如果使用默认配置，给出提示
    if server_ip == default_ip and server_port == default_port:
        print("注意: 使用默认配置 10.161.105.29:8000")
        print("如果TCP服务器在其他端口，请使用: python interactive_tcp_client.py <IP> <PORT>")
        print("例如: python interactive_tcp_client.py 127.0.0.1 8888")
        print()

    # 启动交互式客户端
    interactive_client(server_ip, server_port)

if __name__ == "__main__":
    main()
