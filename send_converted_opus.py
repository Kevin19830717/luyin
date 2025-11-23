#!/usr/bin/env python3
"""
发送转换后的OPUS文件到TCP服务器进行测试
"""

import socket
import struct
import json
import os

def send_opus_audio(sock, opus_file_path):
    """发送OPUS音频文件 (类型2)"""
    if not os.path.exists(opus_file_path):
        print(f"OPUS文件不存在: {opus_file_path}")
        return False

    print(f"发送OPUS音频文件: {opus_file_path}")

    # 读取OPUS文件
    with open(opus_file_path, 'rb') as f:
        opus_data = f.read()

    # 构建音频数据头 (采样率4字节 + 通道数4字节 + 格式长度1字节 + 格式字符串 + 音频数据)
    sample_rate = 16000  # 16kHz
    channels = 1  # 单声道
    format_type = "opus"
    format_bytes = format_type.encode('utf-8')
    format_len = len(format_bytes)

    # 构建数据包
    header = struct.pack('>I', sample_rate)  # 采样率
    header += struct.pack('>I', channels)   # 通道数
    header += bytes([format_len])          # 格式长度
    header += format_bytes                  # 格式字符串

    audio_packet = header + opus_data
    packet_length = len(audio_packet)

    # 构建消息头 (4字节长度 + 1字节类型)
    message_header = struct.pack('>I', packet_length) + b'\x02'

    # 发送消息
    full_message = message_header + audio_packet
    print(f"发送消息头: {message_header.hex()}")
    print(f"音频包长度: {packet_length}")
    print(f"完整消息长度: {len(full_message)}")

    sent = sock.send(full_message)
    print(f"实际发送字节数: {sent}")
    print(f"OPUS音频发送完成，大小: {len(opus_data)} bytes")
    return True

def receive_response(sock):
    """接收服务器响应"""
    try:
        # 接收消息头
        header = sock.recv(5)
        if len(header) != 5:
            print("接收消息头失败")
            return None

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
                response = json.loads(data.decode('utf-8'))
                print(f"收到服务器响应 (类型{msg_type}): {response}")
                return response
            else:
                print("接收消息体失败")
                return None
        else:
            print(f"收到服务器响应 (类型{msg_type}): 空消息")
            return None

    except Exception as e:
        print(f"接收响应失败: {e}")
        return None

def main():
    """主函数"""
    # 服务器配置
    server_ip = '10.161.105.29'
    server_port = 8888

    # OPUS文件路径
    opus_file = 'received_files/received_录音.opus'

    print("=" * 60)
    print("发送转换后的OPUS文件测试")
    print(f"服务器: {server_ip}:{server_port}")
    print(f"文件: {opus_file}")
    print("=" * 60)

    try:
        # 连接服务器
        print(f"连接到服务器 {server_ip}:{server_port}...")
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(10.0)
        sock.connect((server_ip, server_port))
        print("连接成功!")

        # 发送OPUS文件
        print("\n" + "="*50)
        print("发送OPUS音频文件")
        success = send_opus_audio(sock, opus_file)

        if success:
            # 接收服务器响应
            print("\n等待服务器响应...")
            response = receive_response(sock)

            if response and response.get('type') == 'opus_processed':
                print("\nOPUS文件处理成功!")
                print(f"识别结果: {response.get('text', 'N/A')}")
                print(f"WAV文件: {response.get('wav_file', 'N/A')}")
                print(f"文件ID: {response.get('file_id', 'N/A')}")
            else:
                print("服务器处理失败")
        else:
            print("发送失败")

        # 等待一段时间，确保服务器有时间处理
        print("等待服务器处理完成...")
        import time
        time.sleep(3)

        # 关闭连接
        sock.close()
        print("\n连接已关闭")

    except ConnectionRefusedError:
        print(f"连接失败: 无法连接到 {server_ip}:{server_port}")
        print("请确保TCP服务器正在运行")
    except socket.timeout:
        print("连接超时")
    except Exception as e:
        print(f"发生错误: {e}")

    print("=" * 60)

if __name__ == "__main__":
    main()
