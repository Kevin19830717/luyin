import os
import wave
import paho.mqtt.client as mqtt
import time
import struct
from collections import deque


class MQTTAudioServer:
    def __init__(self):
        """
        初始化MQTT音频服务器
        """
        # MQTT服务器配置
        self.broker = "10.151.19.202"  # MQTT代理地址
        self.port = 1883  # MQTT端口
        self.topic = "device/data"  # 订阅的主题

        # 音频参数配置
        self.sample_rate = 16000  # 采样率16kHz
        self.channels = 1  # 单声道
        self.sample_width = 2  # 16-bit采样宽度(2字节)

        # 缓冲区配置
        self.target_duration = float('inf')  # 无限大目标时长
        self.timeout = 1.0  # 1秒无数据即保存
        self.pcm_buffer = bytearray()  # PCM数据缓冲区
        self.last_msg_time = time.time()  # 最后消息时间戳

        # 文件保存配置
        self.base_output_path = r"C:\Users\Kevin\Desktop\测试文件.wav"
        self.file_counter = 1

        # 初始化MQTT客户端
        self.client = mqtt.Client()
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message

    def print_raw_message(self, msg):
        """
        原样打印收到的MQTT消息
        :param msg: MQTT消息对象
        """
        print("\n" + "=" * 60)
        print(f"📨 RAW MESSAGE RECEIVED [Topic: {msg.topic}]")
        print(f"📏 Message Length: {len(msg.payload)} bytes")
        print("-" * 20 + " Content Start " + "-" * 20)

        # 尝试以文本形式打印
        try:
            content = msg.payload.decode('utf-8')
            if len(content) > 100:
                print(content[:100] + "...(truncated)")
            else:
                print(content)
        except UnicodeDecodeError:
            # 二进制数据转为十六进制打印
            hex_data = ' '.join(f'{b:02x}' for b in msg.payload[:50])
            if len(msg.payload) > 50:
                hex_data += " ..."
            print(f"🔢 Hex Data: {hex_data}")

        print("-" * 20 + " Content End " + "-" * 21 + "\n")

    def is_valid_pcm(self, data):
        """
        严格验证是否为有效的PCM音频数据
        :param data: 待验证的数据
        :return: bool
        """
        # 基本长度检查
        if len(data) < self.sample_width * 10:  # 至少10个样本
            return False
        if len(data) % self.sample_width != 0:
            return False

        # 样本值范围检查
        valid_samples = 0
        total_samples = min(100, len(data) // self.sample_width)

        for i in range(0, total_samples * self.sample_width, self.sample_width):
            try:
                # 小端16-bit有符号整数解析
                sample = struct.unpack('<h', data[i:i + self.sample_width])[0]
                if -32768 <= sample <= 32767:
                    valid_samples += 1
                else:
                    return False
            except:
                return False

        # 有效样本比例要求
        return valid_samples / total_samples >= 0.95

    def on_connect(self, client, userdata, flags, rc):
        """
        MQTT连接回调
        """
        connection_status = {
            0: "Success",
            1: "Incorrect protocol version",
            2: "Invalid client identifier",
            3: "Server unavailable",
            4: "Bad username/password",
            5: "Not authorized"
        }.get(rc, f"Unknown code {rc}")

        print(f"🔗 MQTT Connection: {connection_status}")
        client.subscribe(self.topic)
        print(f"👂 Subscribed to topic: {self.topic}")

    def on_message(self, client, userdata, msg):
        """
        MQTT消息接收回调
        """
        current_time = time.time()

        # 1. 始终先打印原始消息
        self.print_raw_message(msg)

        # 2. 处理PCM数据
        # if self.is_valid_pcm(msg.payload):
        #     print("🎵 Valid PCM audio data detected")
        #
        #     # 更新缓冲区和最后接收时间
        #     self.pcm_buffer.extend(msg.payload)
        #     self.last_msg_time = current_time
        #
        #     # 计算当前缓冲时长
        #     buffer_duration = len(self.pcm_buffer) / (self.sample_rate * self.sample_width)
        #     print(f"⏱️ Buffer duration: {buffer_duration:.3f} seconds")
        #
        #     # 检查超时条件
        #     if current_time - self.last_msg_time > self.timeout:
        #         self.save_pcm_as_wav()
        #         self.pcm_buffer = bytearray()
        #         print("🔄 Buffer reset")
        # else:
        #     print("📝 Non-PCM data (ignored for audio processing)")

    def get_output_filename(self):
        """
        生成带编号的输出文件名
        :return: 完整文件路径
        """
        base, ext = os.path.splitext(self.base_output_path)
        while True:
            filename = f"{base}_{self.file_counter}{ext}" if self.file_counter > 1 else self.base_output_path
            if not os.path.exists(filename):
                return filename
            self.file_counter += 1

    def save_pcm_as_wav(self):
        """
        将PCM缓冲区保存为WAV文件
        """
        if not self.pcm_buffer:
            print("⚠️ Empty buffer, nothing to save")
            return

        output_file = self.get_output_filename()
        duration = len(self.pcm_buffer) / (self.sample_rate * self.sample_width)

        try:
            print(f"\n💾 Saving audio ({duration:.3f}s) to: {output_file}")

            # 确保目录存在
            os.makedirs(os.path.dirname(output_file), exist_ok=True)

            # 写入WAV文件
            with wave.open(output_file, 'wb') as wav_file:
                wav_file.setnchannels(self.channels)
                wav_file.setsampwidth(self.sample_width)
                wav_file.setframerate(self.sample_rate)
                wav_file.writeframes(self.pcm_buffer)

            print(f"✅ Successfully saved WAV file")
            self.file_counter += 1

        except Exception as e:
            print(f"❌ Failed to save WAV: {str(e)}")
            # 打印错误堆栈
            import traceback
            traceback.print_exc()

    def start(self):
        """
        启动MQTT服务器
        """
        print("\n" + "=" * 60)
        print("🎧 MQTT Audio Server Starting...")
        print(f"🔊 Audio Config: {self.sample_rate}Hz, {self.channels} channel(s), {self.sample_width * 8}-bit")
        print(f"⏱️ Save timeout: {self.timeout} seconds")
        print("=" * 60 + "\n")

        try:
            self.client.connect(self.broker, self.port, 60)
            self.client.loop_forever()
        except KeyboardInterrupt:
            print("\nServer shutdown by user")
        except Exception as e:
            print(f"Server crashed: {str(e)}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    server = MQTTAudioServer()
    server.start()