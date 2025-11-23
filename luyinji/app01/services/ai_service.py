from zhipuai import ZhipuAI
from django.conf import settings

class AIService:
    def __init__(self):
        """初始化智谱AI客户端（延迟初始化）"""
        self.client = None
        self.api_key = settings.ZHIPUAI_API_KEY
    
    def _get_client(self):
        """获取或创建客户端实例"""
        if self.client is None:
            self.client = ZhipuAI(api_key=self.api_key)
        return self.client

    def generate_stream_response(self, txta, txtb):
        """
        生成流式AI响应

        参数:
            txta: 音频转文字后的文本
            txtb: 用户输入的指令文本

        返回:
            原始流式响应对象
        """
        print(f"\n[AI请求] 用户输入: {txtb}")
        print(f"[AI请求] 音频文本: {txta[:100]}...")  # 只打印前100字符避免过长

        return self._get_client().chat.completions.create(
            model="GLM-4-Flash",
            messages=[{
                "role": "user",
                "content": f"你现在是一个录音机ai助手，接下来我会给你两段文本，第一个文本是该录音文件转文字后的文本（由于语音识别工具的局限性，"
                           f"你需要先进行一轮纠错，尽量做到还原录音内容本身），第二个文本是用户在前端页面输入的针对该录音文本提出的想要进行的操作"
                           f"（比如有可能让你总结一下这段录音的主要内容等等要求），你需要结合这两段文本进行回答，直接回答就好了，不要添加额外说明或者一些向我确认性的一些语言，直接回答：\n"
                           f"音频内容：{txta}\n"
                           f"用户要求：{txtb}\n"
                           f"回答："
            }],
            stream=True  # 强制启用流式
        )

    def process_stream(self, response):
        """
        处理流式响应

        参数:
            response: 流式响应对象

        生成器:
            每次迭代返回格式化后的数据块
        """
        full_response = ""
        for chunk in response:
            content = chunk.choices[0].delta.content or ""
            full_response += content

            # 实时打印AI回答片段
            if content.strip():
                print(f" {content}", end='', flush=True)

            yield {
                'content': content,
                'finished': chunk.choices[0].finish_reason == 'stop'
            }

    def generate_chat_stream_response(self, message):
        """生成通用聊天的流式AI响应"""
        print(f"\n[聊天请求] 用户输入: {message}")
        
        return self._get_client().chat.completions.create(
            model="GLM-4-Flash",
            messages=[{
                "role": "user",
                "content": message
            }],
            stream=True
        )
    
    def generate_complete_response(self, txta, txtb):
        """生成完整的AI响应"""
        print(f"\n[AI请求] 用户输入: {txtb}")
        print(f"[AI请求] 音频文本: {txta[:100]}...")  # 只打印前100字符避免过长

        response = self._get_client().chat.completions.create(
            model="GLM-4-Flash",
            messages=[{
                "role": "user",
                "content": f"你现在是一个录音机ai助手，接下来我会给你两段文本，第一个文本是该录音文件转文字后的文本（由于语音识别工具的局限性，"
                           f"你需要先进行一轮纠错，尽量做到还原录音内容本身），第二个文本是用户在前端页面输入的针对该录音文本提出的想要进行的操作"
                           f"（比如有可能让你总结一下这段录音的主要内容等等要求），你需要结合这两段文本进行回答，直接回答就好了，不要添加额外说明或者一些向我确认性的一些语言，直接回答：\n"
                           f"音频内容：{txta}\n"
                           f"用户要求：{txtb}\n"
                           f"回答："
            }],
            stream=False  # 非流式
        )
        return response.choices[0].message.content
