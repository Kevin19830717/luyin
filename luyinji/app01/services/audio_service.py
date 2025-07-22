import os
import whisper
from django.conf import settings
import contextlib
import wave
try:
    import opencc
except ImportError:
    opencc = None

class AudioService:
    _model = None

    @classmethod
    def get_model(cls):
        if cls._model is None:
            # 加载 Whisper 模型（基础版）
            cls._model = whisper.load_model("base")
        return cls._model

    def get_duration(self, file_path):
        """保留原有获取时长的方法不变"""
        try:
            with contextlib.closing(wave.open(file_path, 'r')) as f:
                frames = f.getnframes()
                rate = f.getframerate()
                duration = frames / float(rate)
                minutes = int(duration // 60)
                seconds = int(duration % 60)
                return f"{minutes:02d}:{seconds:02d}"
        except Exception as e:
            print(f"Error getting duration: {e}")
            return "00:00"

    def convert_to_text(self, audio_path):
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"音频文件不存在: {audio_path}")

        try:
            model = self.get_model()
            # 使用 Whisper 进行语音识别，指定简体中文
            result = model.transcribe(audio_path, fp16=False, language="zh")
            text = result["text"]
            
            # 繁简转换
            if opencc:
                try:
                    converter = opencc.OpenCC('t2s')  # 繁体转简体
                    text = converter.convert(text)
                except Exception as e:
                    print(f"繁简转换错误: {e}")
            
            return text
        except Exception as e:
            print(f"Whisper 识别错误: {e}")
            return ""
