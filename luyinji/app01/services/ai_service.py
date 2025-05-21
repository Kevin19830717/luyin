from zhipuai import ZhipuAI
from django.conf import settings

class AIService:
    def __init__(self):
        self.client = ZhipuAI(api_key=settings.ZHIPUAI_API_KEY)

    def generate_response(self, txta, txtb):
        response = self.client.chat.completions.create(
            model="GLM-4-Flash",
            messages=[{
                "role": "user",
                "content": f"请根据以下音频内容直接回答问题，不要添加额外说明：\n"
                          f"音频内容：{txta}\n"
                          f"用户要求：{txtb}\n"
                          f"回答："
            }],
            stream=False
        )
        return response.choices[0].message.content