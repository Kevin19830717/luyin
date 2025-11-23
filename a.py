import socket
import os
import threading


def handle_client(client_socket, client_address):
    """
    处理客户端连接和文件接收

    Args:
        client_socket: 客户端socket对象
        client_address: 客户端地址
    """
    try:
        print(f"客户端 {client_address} 已连接")

        # 接收文件信息（文件名|文件大小）
        file_info = client_socket.recv(1024).decode('utf-8')
        file_name, file_size = file_info.split('|')
        file_size = int(file_size)

        print(f"准备接收文件: {file_name}")
        print(f"文件大小: {file_size} 字节")

        # 发送准备接收确认
        client_socket.send("READY".encode('utf-8'))

        # 创建接收文件的保存路径
        received_dir = "received_files"
        if not os.path.exists(received_dir):
            os.makedirs(received_dir)

        save_path = os.path.join(received_dir, f"{file_name}")
        
        # 新增：创建桌面路径保存原始数据
        desktop_path = os.path.join(os.environ["USERPROFILE"], "Desktop", "received_data.txt")

        # 接收文件内容
        with open(save_path, 'wb') as file, open(desktop_path, 'wb') as desktop_file:
            bytes_received = 0
            while bytes_received < file_size:
                # 计算本次应该接收的字节数
                remaining = file_size - bytes_received
                chunk_size = min(4096, remaining)

                data = client_socket.recv(chunk_size)
                if not data:
                    break

                file.write(data)
                desktop_file.write(data)  # 新增：写入桌面文件
                bytes_received += len(data)

                # 显示接收进度
                progress = (bytes_received / file_size) * 100
                print(f"\r接收进度: {progress:.1f}% ({bytes_received}/{file_size} 字节)", end="")

        print(f"\n文件接收完成! 保存为: {save_path}")
        print(f"原始数据已保存到桌面: {desktop_path}")  # 新增：提示保存到桌面路径

        # 发送接收完成确认
        client_socket.send("文件接收成功!".encode('utf-8'))

    except Exception as e:
        print(f"处理客户端 {client_address} 时发生错误: {e}")
        try:
            client_socket.send(f"服务器错误: {e}".encode('utf-8'))
        except:
            pass
    finally:
        client_socket.close()
        print(f"客户端 {client_address} 连接已关闭")


def start_server(host='192.168.67.250', port=5555):
    """
    启动TCP服务器

    Args:
        host (str): 服务器主机地址
        port (int): 服务器端口号
    """
    try:
        # 创建TCP socket
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        # 设置socket选项，允许地址重用
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        # 绑定地址和端口
        server_socket.bind((host, port))

        # 开始监听，最大连接数为5
        server_socket.listen(5)

        print(f"TCP服务器启动成功!")
        print(f"监听地址: {host}:{port}")
        print("等待客户端连接...")
        print("按 Ctrl+C 停止服务器")
        print("=" * 40)

        while True:
            # 接受客户端连接
            client_socket, client_address = server_socket.accept()

            # 为每个客户端创建新线程处理
            client_thread = threading.Thread(
                target=handle_client,
                args=(client_socket, client_address)
            )
            client_thread.daemon = True  # 设置为守护线程
            client_thread.start()

    except KeyboardInterrupt:
        print("\n服务器正在关闭...")
    except Exception as e:
        print(f"服务器错误: {e}")
    finally:
        try:
            server_socket.close()
            print("服务器已关闭")
        except:
            pass


if __name__ == "__main__":
    # 配置服务器参数
    SERVER_HOST = '192.168.67.250'  # 服务器IP地址
    SERVER_PORT = 5555  # 服务器端口号

    print("TCP音频文件传输服务器")
    print("=" * 30)

    # 启动服务器
    start_server(SERVER_HOST, SERVER_PORT)