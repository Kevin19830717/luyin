import edge_tts
import asyncio
import json
import os

class Edge_TTS:
    def __init__(self):
        self.voice_name = "zh-CN-XiaoxiaoNeural"
        self.language = "zh-CN"
        self.voice_type = "female"


    async def test_to_speech(self, text, audio_path):
        communicate = edge_tts.Communicate(text, self.voice_name)
        await communicate.save(audio_path)
        return audio_path