import os

from zhipuai import ZhipuAI
import yinpinshibie
# 初始化ZhipuAI客户端，填入你的API Key
client = ZhipuAI(api_key="f47784c60a6c4b11bae688d4a364606c.xPiOsywdhgb3sojb")
import asyncio
# 流式输出示例
def streaming_output():
    response = client.chat.completions.create(
        model="GLM-4-Flash",
        messages=[
            {"role": "user", "content": "背琵琶行"}
        ],
        stream=True
    )
    for chunk in response:
        print(chunk.choices[0].delta.content,end='')

if __name__ == "__main__":
    tts=yinpinshibie.Edge_TTS()
    put=asyncio.run(tts.test_to_speech("你好","test.mp3"))
    os.system(f" start{put}")
    streaming_output()