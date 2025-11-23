from pathlib import Path
import whisper
#
# try:
    # 加载预训练的 Whisper 模型
model = whisper.load_model("base")

# 音频文件的绝对路径
audio_path = Path(r"C:\\Users\\Kevin\\Desktop\\_844.wav")

if audio_path.exists():
    print("文件存在")
    # 加载音频文件
    audio = whisper.load_audio(str(audio_path))
    # 对音频进行填充或裁剪，使其长度符合模型要求
    audio = whisper.pad_or_trim(audio)
    # 计算音频的对数梅尔频谱
    mel = whisper.log_mel_spectrogram(audio).to(model.device)
    # 解码选项，设置为不使用 FP16 以避免某些硬件不支持的问题
    options = whisper.DecodingOptions(fp16=False)
    # 对音频进行解码，得到识别结果
    result = whisper.decode(model, mel, options)
    # 打印识别出的文本
    print(result.text)
else:
    print(f"文件 {audio_path} 不存在")

# except FileNotFoundError:
#     print(f"错误：未找到音频文件 {audio_path}。请检查文件路径是否正确。")
# except Exception as e:
#     print(f"发生未知错误：{e}")
