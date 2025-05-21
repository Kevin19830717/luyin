import os
import wave
import json
from vosk import Model, KaldiRecognizer
from django.conf import settings

class AudioService:
    _model = None

    @classmethod
    def get_model(cls):
        if cls._model is None:
            if not os.path.exists(settings.VOSK_MODEL_PATH):
                raise RuntimeError(f"VOSK模型路径不存在: {settings.VOSK_MODEL_PATH}")
            cls._model = Model(settings.VOSK_MODEL_PATH)
        return cls._model

    def convert_to_text(self, audio_path):
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"音频文件不存在: {audio_path}")

        model = self.get_model()
        try:
            wf = wave.open(audio_path, "rb")
            if wf.getnchannels() != 1 or wf.getsampwidth() != 2:
                raise ValueError("仅支持单声道16位WAV格式")

            rec = KaldiRecognizer(model, wf.getframerate())
            rec.SetWords(True)

            results = []
            while True:
                data = wf.readframes(4000)
                if len(data) == 0:
                    break
                if rec.AcceptWaveform(data):
                    res = json.loads(rec.Result())
                    results.append(res.get('text', ''))

            final = json.loads(rec.FinalResult())
            results.append(final.get('text', ''))
            return ' '.join(filter(None, results))
        finally:
            if 'wf' in locals():
                wf.close()