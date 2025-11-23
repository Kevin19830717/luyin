#!/usr/bin/env python3
"""
将WAV文件转换为OPUS格式的脚本
使用FFmpeg进行高质量编码
"""

import os
import sys
import wave
from pathlib import Path

class WavToOpusConverter:
    def __init__(self):
        # 音频参数设置 - 适合语音通信
        self.sample_rate = 16000    # 16kHz 采样率
        self.channels = 1           # 单声道
        self.bitrate = "64k"        # 64kbps 比特率

    def get_wav_info(self, wav_path):
        """获取WAV文件信息"""
        try:
            with wave.open(wav_path, 'rb') as wav_file:
                channels = wav_file.getnchannels()
                sample_rate = wav_file.getframerate()
                sample_width = wav_file.getsampwidth()
                frames = wav_file.getnframes()
                duration = frames / float(sample_rate)

                return {
                    'channels': channels,
                    'sample_rate': sample_rate,
                    'sample_width': sample_width,
                    'frames': frames,
                    'duration': duration
                }
        except Exception as e:
            print(f"读取WAV文件信息失败: {e}")
            return None

    def convert_wav_to_opus(self, input_wav, output_opus):
        """
        将WAV文件转换为OPUS格式

        Args:
            input_wav (str): 输入WAV文件路径
            output_opus (str): 输出OPUS文件路径
        """
        try:
            # 检查输入文件是否存在
            if not os.path.exists(input_wav):
                print(f"错误: 输入文件不存在 - {input_wav}")
                return False

            # 获取WAV文件信息
            wav_info = self.get_wav_info(input_wav)
            if not wav_info:
                return False

            print("=" * 60)
            print("WAV转OPUS转换开始")
            print(f"输入文件: {input_wav}")
            print(f"输出文件: {output_opus}")
            print(f"WAV信息:")
            print(f"  通道数: {wav_info['channels']}")
            print(f"  采样率: {wav_info['sample_rate']} Hz")
            print(f"  采样位宽: {wav_info['sample_width'] * 8} bit")
            print(f"  时长: {wav_info['duration']:.2f} 秒")
            print(f"  帧数: {wav_info['frames']}")
            print("=" * 60)

            # 确保输出目录存在
            output_dir = os.path.dirname(output_opus)
            if output_dir and not os.path.exists(output_dir):
                os.makedirs(output_dir)
                print(f"创建输出目录: {output_dir}")

            # 构建FFmpeg命令
            # 使用libopus编码器，设置语音优化参数
            ffmpeg_path = r"ffmpeg-master-latest-win64-gpl-shared\bin\ffmpeg.exe"
            cmd = (
                f'"{ffmpeg_path}" -y '
                f'-i "{input_wav}" '
                f'-c:a libopus '
                f'-application audio '           # 语音应用
                f'-b:a {self.bitrate} '          # 比特率
                f'-vbr on '                      # 启用VBR
                f'-compression_level 10 '       # 最高压缩级别
                f'-frame_duration 60 '          # 60ms帧
                f'-ar {self.sample_rate} '       # 采样率转换
                f'-ac {self.channels} '          # 声道数转换
                f'-avoid_negative_ts make_zero ' # 处理时间戳问题
                f'"{output_opus}"'
            )

            print("执行FFmpeg命令:")
            print(cmd)
            print("-" * 60)

            # 执行转换
            import subprocess
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

            if result.returncode == 0:
                # 检查输出文件
                if os.path.exists(output_opus):
                    output_size = os.path.getsize(output_opus)
                    compression_ratio = output_size / os.path.getsize(input_wav)

                    print("=" * 60)
                    print("转换成功!")
                    print(f"输出文件: {output_opus}")
                    print(f"文件大小: {output_size} bytes")
                    print(f"压缩比: {compression_ratio:.2f}")
                    print("=" * 60)
                    return True
                else:
                    print("错误: 输出文件未生成")
                    return False
            else:
                print("FFmpeg转换失败:")
                print("STDOUT:", result.stdout)
                print("STDERR:", result.stderr)
                return False

        except Exception as e:
            print(f"转换过程中发生错误: {e}")
            return False

def main():
    """主函数"""
    # 检查命令行参数
    if len(sys.argv) != 3:
        print("用法: python wav_to_opus.py <输入WAV文件> <输出OPUS文件>")
        print("示例: python wav_to_opus.py received_录音.wav output.opus")
        sys.exit(1)

    input_wav = sys.argv[1]
    output_opus = sys.argv[2]

    # 创建转换器并执行转换
    converter = WavToOpusConverter()
    success = converter.convert_wav_to_opus(input_wav, output_opus)

    sys.exit(0 if success else 1)

if __name__ == "__main__":
    # 如果直接运行脚本，使用默认文件
    if len(sys.argv) == 1:
        print("使用默认文件进行转换...")
        input_wav = "srkl\srkl.wav"
        output_opus = "received_files/received_录音srkl.opus"

        converter = WavToOpusConverter()
        success = converter.convert_wav_to_opus(input_wav, output_opus)
        sys.exit(0 if success else 1)
    else:
        main()
