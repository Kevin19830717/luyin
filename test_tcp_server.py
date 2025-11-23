import socket
import struct  # 需要添加这个import
import time


def tcp_client():
    # 服务器地址和端口 - 修正为正确的端口
    server_ip = '10.161.105.29'
    server_port = 8888  # 修正：TCP服务器在8888端口

    def connect_to_server():
        """连接到服务器并返回socket对象"""
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.settimeout(5.0)  # 设置超时时间
        try:
            print(f"正在连接服务器 {server_ip}:{server_port}...")
            client_socket.connect((server_ip, server_port))
            print("连接成功！")
            return client_socket
        except Exception as e:
            print(f"连接失败: {e}")
            return None

    # 初始连接
    client_socket = connect_to_server()
    if not client_socket:
        return

    try:
        while True:
            # 获取用户输入
            message = input("请输入要发送的消息 (输入 'quit' 退出): ")

            if message.lower() == 'quit':
                print("退出程序")
                break

            # 使用正确的协议格式发送消息
            try:
                # 编码消息
                message_data = message.encode('utf-8')
                message_length = len(message_data)

                # 构建协议头: 4字节大端长度 + 1字节类型(3=文字消息)
                header = struct.pack('>I', message_length) + b'\x02'

                # 发送完整消息
                client_socket.sendall(header + message_data)
                print(f"消息发送成功: '{message}' ({message_length}字节)")

                # 接收服务器响应
                try:
                    response_header = client_socket.recv(5)
                    if len(response_header) == 5:
                        resp_length = struct.unpack('>I', response_header[:4])[0]
                        resp_type = response_header[4]

                        if resp_length > 0:
                            response_data = client_socket.recv(resp_length)
                            response_text = response_data.decode('utf-8', errors='ignore')
                            print(f"服务器响应: {response_text}")
                        else:
                            print("服务器响应: 空响应")
                    else:
                        print("接收响应头失败")

                except socket.timeout:
                    print("等待服务器响应超时")
                except Exception as resp_e:
                    print(f"接收响应失败: {resp_e}")

            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError) as e:
                print(f"连接已断开: {e}")
                print("尝试重新连接...")
                client_socket.close()
                client_socket = connect_to_server()
                if not client_socket:
                    print("重连失败，程序退出")
                    break

            except Exception as e:
                print(f"消息发送失败: {e}")
                break

    except KeyboardInterrupt:
        print("\n用户中断程序")
    except Exception as e:
        print(f"发生错误: {e}")
    finally:
        # 关闭连接
        try:
            client_socket.close()
        except:
            pass
        print("连接已关闭")


if __name__ == "__main__":
    tcp_client()