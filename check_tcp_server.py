#!/usr/bin/env python3
"""
检查TCP服务器状态
"""

import socket
import sys

def check_tcp_server(host='127.0.0.1', port=8888):
    """检查TCP服务器是否在运行"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5.0)  # 5秒超时
        result = sock.connect_ex((host, port))
        sock.close()

        if result == 0:
            print(f"TCP服务器正在运行: {host}:{port}")
            return True
        else:
            print(f"TCP服务器未运行或无法连接: {host}:{port}")
            return False

    except Exception as e:
        print(f"检查TCP服务器失败: {e}")
        return False

def main():
    """主函数"""
    # 默认配置
    default_host = '127.0.0.1'
    default_port = 8888

    # 检查命令行参数
    if len(sys.argv) >= 2:
        host = sys.argv[1]
    else:
        host = default_host

    if len(sys.argv) >= 3:
        try:
            port = int(sys.argv[2])
        except ValueError:
            print(f"无效的端口号: {sys.argv[2]}")
            return
    else:
        port = default_port

    print("=== TCP服务器状态检查 ===")
    print(f"检查地址: {host}:{port}")

    is_running = check_tcp_server(host, port)

    if not is_running:
        print("\n故障排除建议:")
        print("1. 确认TCP服务器已启动")
        print("2. 检查IP地址和端口是否正确")
        print("3. 检查防火墙设置")
        print("4. 尝试使用: python test_tcp_server.py (独立启动TCP服务器)")
        print("5. 或使用: python manage.py runserver_with_tcp --tcp-host=127.0.0.1 --tcp-port=8888")

    return is_running

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
