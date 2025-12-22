#!/usr/bin/env python3
"""
ESP32 AI语音交互服务
集成智谱AI用于语音识别和智能回复
"""

from zai import ZhipuAiClient
import pyttsx3
import time

class ESP32AIService:
    """ESP32项目的AI语音交互服务"""

    def __init__(self, api_key):
        # 初始化智谱AI客户端
        self.ai_client = ZhipuAiClient(api_key=api_key)
        self.model = "glm-4.5-flash"

        # 初始化TTS引擎
        self.tts_engine = self._setup_tts()

        print("[ESP32-AI] 服务初始化完成")

    def _setup_tts(self):
        """设置中文TTS"""
        engine = pyttsx3.init()

        # 设置中文语音
        voices = engine.getProperty('voices')
        for voice in voices:
            if any(keyword in voice.name.lower() for keyword in [
                'chinese', '中文', 'huihui'
            ]):
                engine.setProperty('voice', voice.id)
                break

        engine.setProperty('rate', 180)
        engine.setProperty('volume', 0.8)
        return engine

    def process_voice_command(self, voice_text):
        """处理语音命令并生成回复"""
        print(f"[ESP32-AI] 收到语音输入: {voice_text}")

        # 生成AI回复
        ai_response = self._generate_ai_response(voice_text)

        # 语音合成并播放
        self._speak_response(ai_response)

        return ai_response

    def _generate_ai_response(self, user_input):
        """使用智谱AI生成智能回复"""
        try:
            prompt = f"""你是一个智能语音助手，用户的语音输入是："{user_input}"

请生成一个简洁、自然的语音回复。要求：
1. 回复长度控制在20-50字以内
2. 语气友好、亲切
3. 如果是问题，尽量直接回答
4. 如果是命令，确认执行
5. 如果是闲聊，保持对话流畅

直接回复内容，不要添加其他说明："""

            messages = [{"role": "user", "content": prompt}]

            response = self.ai_client.chat.completions.create(
                model=self.model,
                messages=messages,
                thinking={"type": "disabled"},  # 快速回复
                stream=False,
                max_tokens=200,
                temperature=0.7
            )

            ai_reply = response.choices[0].message.content.strip()
            print(f"[ESP32-AI] AI回复: {ai_reply}")
            return ai_reply

        except Exception as e:
            error_msg = f"AI服务暂时不可用：{str(e)}"
            print(f"[ESP32-AI] 错误: {error_msg}")
            return "抱歉，AI服务暂时不可用，请稍后再试。"

    def _speak_response(self, text):
        """语音合成并播放回复"""
        try:
            print(f"[ESP32-AI] 播放语音: {text}")
            self.tts_engine.say(text)
            self.tts_engine.runAndWait()
        except Exception as e:
            print(f"[ESP32-AI] TTS播放失败: {e}")

    def analyze_sentiment(self, text):
        """分析文本情感"""
        try:
            prompt = f"分析以下文本的情感倾向（积极/消极/中性），并给出简短理由：\n\n{text}"

            messages = [{"role": "user", "content": prompt}]

            response = self.ai_client.chat.completions.create(
                model=self.model,
                messages=messages,
                stream=False,
                max_tokens=100,
                temperature=0.3
            )

            result = response.choices[0].message.content.strip()
            return result

        except Exception as e:
            return f"情感分析失败: {e}"

    def translate_to_english(self, chinese_text):
        """翻译中文到英文"""
        try:
            prompt = f"将以下中文翻译成自然流畅的英语：\n\n{chinese_text}"

            messages = [{"role": "user", "content": prompt}]

            response = self.ai_client.chat.completions.create(
                model=self.model,
                messages=messages,
                stream=False,
                max_tokens=200,
                temperature=0.3
            )

            result = response.choices[0].message.content.strip()
            return result

        except Exception as e:
            return f"翻译失败: {e}"

def demo_esp32_ai_service():
    """演示ESP32 AI服务"""
    print("=== ESP32 AI语音交互服务演示 ===")

    # 初始化服务
    ai_service = ESP32AIService("f47784c60a6c4b11bae688d4a364606c.xPiOsywdhgb3sojb")

    # 模拟一些语音输入
    test_inputs = [
        "你好，帮我开灯",
        "今天天气怎么样",
        "我感觉很开心",
        "播放音乐",
        "再见"
    ]

    print("\n模拟语音交互:")
    print("-" * 40)

    for user_input in test_inputs:
        print(f"\n用户说: {user_input}")
        ai_response = ai_service.process_voice_command(user_input)
        print(f"AI回复: {ai_response}")
        time.sleep(2)  # 模拟对话间隔

    # 演示其他功能
    print("\n其他功能演示:")
    print("-" * 40)

    # 情感分析
    text = "今天工作很顺利，心情非常好！"
    sentiment = ai_service.analyze_sentiment(text)
    print(f"情感分析 - 文本: {text}")
    print(f"结果: {sentiment}")

    # 翻译
    chinese = "人工智能正在改变世界"
    english = ai_service.translate_to_english(chinese)
    print(f"\n翻译 - 中文: {chinese}")
    print(f"英文: {english}")

if __name__ == "__main__":
    demo_esp32_ai_service()
