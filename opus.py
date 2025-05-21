import os
import wave
import opuslib
from pydub import AudioSegment
from pydub.utils import make_chunks


class AudioConverter:
    def __init__(self):
        # 音频参数设置
        self.sample_rate = 16000
        self.channels = 1
        self.sample_width = 2  # 16-bit
        self.frame_size = 960  # OPUS 典型帧大小(60ms for 16kHz)

        # 初始化OPUS编码器
        self.encoder = opuslib.Encoder(self.sample_rate, self.channels, 'audio')
        self.encoder.bitrate = 64000  # 设置编码比特率

    def wav_to_opus(self, input_path, output_path):
        """转换WAV到标准OPUS格式"""
        try:
            # 1. 加载并统一音频格式
            audio = AudioSegment.from_file(input_path)
            audio = audio.set_frame_rate(self.sample_rate)
            audio = audio.set_channels(self.channels)
            audio = audio.set_sample_width(self.sample_width)

            # 2. 导出为临时PCM文件
            temp_pcm = output_path + ".temp.pcm"
            audio.export(temp_pcm, format="raw")

            # 3. 使用ffmpeg直接转换为OPUS
            cmd = (
                f'ffmpeg -y -f s16le -ar {self.sample_rate} -ac {self.channels} '
                f'-i "{temp_pcm}" -c:a libopus -application audio '
                f'-b:a 64k -vbr on -compression_level 10 "{output_path}"'
            )
            os.system(cmd)

            # 4. 清理临时文件
            if os.path.exists(temp_pcm):
                os.remove(temp_pcm)

            print(f"成功转换: {input_path} -> {output_path}")
            return True

        except Exception as e:
            print(f"WAV转OPUS失败: {str(e)}")
            return False

    def opus_to_wav(self, input_path, output_path):
        """转换OPUS回WAV格式"""
        try:
            cmd = (
                f'ffmpeg -y -i "{input_path}" '
                f'-acodec pcm_s16le -ar {self.sample_rate} '
                f'-ac {self.channels} "{output_path}"'
            )
            os.system(cmd)
            print(f"成功转换: {input_path} -> {output_path}")
            return True

        except Exception as e:
            print(f"OPUS转WAV失败: {str(e)}")
            return False

    def print_opus_file_content(file_path):
        try:
            with open(file_path, 'rb') as f:
                # 读取前100个字节作为示例
                content = f.read(1000000)
                print(f"Opus文件的字节为: {content}")
        except Exception as e:
            print(f"读取OPUS文件失败: {str(e)}")


if __name__ == "__main__":
    converter = AudioConverter()

    # 使用原始字符串处理路径
    input_wav = r"C:\Users\Kevin\Desktop\srkl.wav"
    output_opus = r"C:\Users\Kevin\Desktop\output_fixed1.opus"
    output_wav = r"C:\Users\Kevin\Desktop\restored_fixed2.wav"

    # WAV转OPUS
    if converter.wav_to_opus(input_wav, output_opus):
        AudioConverter.print_opus_file_content(output_opus)
        # OPUS转WAV
        converter.opus_to_wav(output_opus, output_wav)