import socket
import threading
import opuslib
import wave
import os
from django.conf import settings


class TCPServer:
    def __init__(self, host='10.161.0.43', port=8000):
        self.host = host
        self.port = port
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.running = False

        # Opus 解码器设置
        self.sample_rate = 16000  # 16kHz
        self.channels = 1  # 单声道
        self.opus_decoder = opuslib.Decoder(self.sample_rate, self.channels)

        # 输出文件路径
        self.output_path = os.path.join(os.path.expanduser('~'), 'Desktop', 'srkl.wav')

    def handle_client(self, client_socket):
        try:
            print(f"Client connected: {client_socket.getpeername()}")

            # 创建 WAV 文件
            with wave.open(self.output_path, 'wb') as wav_file:
                wav_file.setnchannels(self.channels)
                wav_file.setsampwidth(2)  # 16-bit PCM
                wav_file.setframerate(self.sample_rate)

                while self.running:
                    # 接收 Opus 数据
                    opus_data = client_socket.recv(4096)
                    if not opus_data:
                        break

                    # 解码 Opus 到 PCM
                    pcm_data = self.opus_decoder.decode(opus_data, frame_size=960)  # 典型 Opus 帧大小

                    # 写入 WAV 文件
                    wav_file.writeframes(pcm_data)

            print(f"Audio saved to: {self.output_path}")

        except Exception as e:
            print(f"Error handling client: {e}")
        finally:
            client_socket.close()

    def start(self):
        self.running = True
        self.server_socket.bind((self.host, self.port))
        self.server_socket.listen(5)
        print(f"TCP Server listening on {self.host}:{self.port}")

        try:
            while self.running:
                client_socket, addr = self.server_socket.accept()
                client_thread = threading.Thread(
                    target=self.handle_client,
                    args=(client_socket,)
                )
                client_thread.daemon = True
                client_thread.start()
        except KeyboardInterrupt:
            print("Server shutting down...")
        finally:
            self.stop()

    def stop(self):
        self.running = False
        try:
            self.server_socket.close()
        except:
            pass


# 使用方法
if __name__ == '__main__':
    server = TCPServer()
    server.start()