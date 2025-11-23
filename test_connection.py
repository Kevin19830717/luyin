#!/usr/bin/env python3
"""
测试TCP连接状态
"""

import socket
import sys

def test_connection(host='127.0.0.1', port=8888):
    """测试TCP连接"""
    print(f"测试连接到: {host}:{port}")

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(3.0)
        result = sock.connect_ex((host, port))
        sock.close()

        if result == 0:
            print("连接成功 - TCP服务器正在运行")
            return True
        else:
            print("连接失败 - TCP服务器未运行或端口错误")
            return False

    except Exception as e:
        print(f"连接测试出错: {e}")
        return False

if __name__ == "__main__":
    print("=== TCP连接测试 ===")

    # 测试TCP服务器
    success = test_connection('10.161.105.29', 8888)

    if not success:
        print("\n建议检查:")
        print("1. TCP服务器是否已启动: python test_tcp_server.py")
        print("2. 端口是否正确 (默认8888)")
        print("3. 防火墙设置")

    sys.exit(0 if success else 1)
