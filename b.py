import socket
import struct
import os


def tcp_client(server_ip, server_port, message, file_path=None):
    """
    TCP客户端实现
    :param server_ip: 服务器IP
    :param server_port: 服务器端口
    :param message: 要发送的文本消息
    :param file_path: 要传输的文件路径(可选)
    """
    try:
        # 创建TCP socket
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.connect((server_ip, server_port))
        print(f"已连接到服务器 {server_ip}:{server_port}")

        # 1. 发送文本消息(4字节长度 + 消息内容)
        msg_bytes = message.encode('utf-8')
        client_socket.send(struct.pack(">I", len(msg_bytes)))  # 发送消息长度
        client_socket.send(msg_bytes)  # 发送消息内容
        print(f"已发送消息: {message}")

        if file_path:
            # 2. 发送文件名(4字节长度 + 文件名)
            filename = os.path.basename(file_path)
            filename_bytes = filename.encode('utf-8')
            client_socket.send(struct.pack(">I", len(filename_bytes)))
            client_socket.send(filename_bytes)
            print(f"正在发送文件: {filename}")

            # 3. 发送文件大小(4字节)
            file_size = os.path.getsize(file_path)
            client_socket.send(struct.pack(">I", file_size))
            print(f"文件大小: {file_size} bytes")

            # 4. 发送文件内容
            with open(file_path, 'rb') as f:
                while True:
                    chunk = f.read(4096)
                    if not chunk:
                        break
                    client_socket.send(chunk)
            print("文件发送完成")

        # 接收服务器响应
        response_len = struct.unpack(">I", client_socket.recv(4))[0]
        response = client_socket.recv(response_len).decode('utf-8')
        print(f"服务器响应: {response}")

    except Exception as e:
        print(f"发生错误: {e}")
    finally:
        client_socket.close()
        print("连接已关闭")


if __name__ == "__main__":
    # 使用示例
    SERVER_IP = "192.168.67.250"
    SERVER_PORT = 5555
    MESSAGE = "Hello Server! 准备发送音频文件"
    FILE_PATH = "test.wav"  # 替换为你的WAV文件路径

    tcp_client(SERVER_IP, SERVER_PORT, MESSAGE, FILE_PATH)
