#!/usr/bin/env python3
"""
调试TCP连接测试
详细显示连接过程
"""

import socket
import struct
import time
import sys

def debug_tcp_test():
    """详细的TCP连接测试"""
    server_ip = '127.0.0.1'
    server_port = 8888

    print("="*60)
    print("TCP连接调试测试")
    print(f"目标服务器: {server_ip}:{server_port}")
    print("="*60)

    # 步骤1: 检查端口是否可连接
    print("\n步骤1: 检查端口连接性...")
    try:
        test_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        test_sock.settimeout(2.0)
        result = test_sock.connect_ex((server_ip, server_port))
        test_sock.close()

        if result == 0:
            print("✓ 端口连接性检查通过")
        else:
            print("✗ 端口连接性检查失败")
            print(f"错误代码: {result}")
            return False
    except Exception as e:
        print(f"✗ 端口检查出错: {e}")
        return False

    # 步骤2: 建立连接
    print("\n步骤2: 建立TCP连接...")
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        print("✓ Socket创建成功")

        sock.settimeout(5.0)
        print("✓ 超时时间设置完成 (5秒)")

        print(f"正在连接到 {server_ip}:{server_port}...")
        start_time = time.time()
        sock.connect((server_ip, server_port))
        connect_time = time.time() - start_time
        print(f"✓ 连接成功，用时: {connect_time:.3f}秒")
        # 步骤3: 发送数据
        print("\n步骤3: 发送测试数据...")
        message = "Debug Test Message"
        message_data = message.encode('utf-8')
        message_length = len(message_data)

        print(f"消息内容: '{message}'")
        print(f"消息长度: {message_length} 字节")

        # 构建消息头 (4字节长度 + 1字节类型)
        header = struct.pack('>I', message_length) + b'\x03'
        print(f"消息头: {header.hex()}")

        # 发送消息
        send_start = time.time()
        sock.send(header + message_data)
        send_time = time.time() - send_start
        print(f"✓ 发送完成，用时: {send_time:.3f}秒")
        # 步骤4: 等待响应
        print("\n步骤4: 等待服务器响应...")
        print("设置3秒超时等待响应...")

        sock.settimeout(3.0)
        try:
            response_header = sock.recv(5)
            if len(response_header) == 5:
                recv_time = time.time() - send_start
                print(f"✓ 收到响应，用时: {recv_time:.3f}秒")                resp_length = struct.unpack('>I', response_header[:4])[0]
                resp_type = response_header[4]
                print(f"响应类型: {resp_type}")
                print(f"响应长度: {resp_length} 字节")

                if resp_length > 0:
                    response_data = sock.recv(resp_length)
                    print(f"响应内容: {response_data.decode('utf-8', errors='ignore')}")
                else:
                    print("响应内容: 空响应")

                print("✓ 接收响应成功")
            else:
                print(f"✗ 响应头长度错误: {len(response_header)}")
                return False

        except socket.timeout:
            print("✗ 等待响应超时 (3秒)")
            print("这表明服务器接收到了消息但没有发送响应")
            return False

    except ConnectionRefusedError:
        print(f"✗ 连接被拒绝: {server_ip}:{server_port}")
        print("请确保TCP服务器正在运行")
        return False
    except socket.timeout:
        print(f"✗ 连接超时: {server_ip}:{server_port}")
        return False
    except Exception as e:
        print(f"✗ 连接过程中出错: {e}")
        return False
    finally:
        try:
            sock.close()
            print("✓ 连接已关闭")
        except:
            pass

    print("\n" + "="*60)
    print("测试完成!")
    print("如果看到连接成功但服务器没有打印信息，")
    print("说明TCP服务器进程可能有问题。")
    print("="*60)
    return True

if __name__ == "__main__":
    success = debug_tcp_test()
    sys.exit(0 if success else 1)
