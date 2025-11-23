#!/usr/bin/env python3
"""
简单的TCP服务器测试
"""

import socket
import threading
import time

def tcp_server():
    """简单的TCP服务器"""
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind(('127.0.0.1', 8888))
    server_socket.listen(5)

    print("简单TCP服务器启动在 127.0.0.1:8888")

    def handle_client(client_socket, addr):
        print(f"客户端连接: {addr}")
        try:
            while True:
                data = client_socket.recv(1024)
                if not data:
                    break
                print(f"收到数据: {data}")
                client_socket.send(b"OK")
        except:
            pass
        finally:
            client_socket.close()
            print(f"客户端断开: {addr}")

    while True:
        client_socket, addr = server_socket.accept()
        thread = threading.Thread(target=handle_client, args=(client_socket, addr))
        thread.daemon = True
        thread.start()

if __name__ == "__main__":
    tcp_server()
