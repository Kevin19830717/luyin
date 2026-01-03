import base64
import datetime
import hashlib
import hmac
import json
import ssl
from urllib.parse import urlencode

from django.conf import settings
try:
    import websocket as _ws_client
except Exception:
    _ws_client = None

try:
    from websocket._exceptions import WebSocketConnectionClosedException as _WsConnClosed
except Exception:
    _WsConnClosed = None

try:
    from websockets.sync.client import connect as _ws_sync_connect
except Exception:
    _ws_sync_connect = None

try:
    from websockets.exceptions import ConnectionClosed as _WsSyncClosed
except Exception:
    _WsSyncClosed = None


class _SparkDelta:
    def __init__(self, content):
        self.content = content


class _SparkChoice:
    def __init__(self, delta, finish_reason):
        self.delta = delta
        self.finish_reason = finish_reason


class _SparkChunk:
    def __init__(self, content, finish_reason):
        self.choices = [_SparkChoice(_SparkDelta(content), finish_reason)]


class AIService:
    def __init__(self):
        self.app_id = settings.SPARK_APP_ID
        self.api_key = settings.SPARK_API_KEY
        self.api_secret = settings.SPARK_API_SECRET
        self.host = getattr(settings, "SPARK_API_HOST", "spark-api.xf-yun.com")
        self.path = getattr(settings, "SPARK_API_PATH", "/v1.1/chat")
        self.domain = getattr(settings, "SPARK_DOMAIN", "general")

    def _create_signed_url(self):
        date = datetime.datetime.now(datetime.UTC).strftime("%a, %d %b %Y %H:%M:%S GMT")
        signature_origin = "host: {0}\n".format(self.host)
        signature_origin += "date: {0}\n".format(date)
        signature_origin += "GET {0} HTTP/1.1".format(self.path)

        signature_sha = hmac.new(
            self.api_secret.encode("utf-8"),
            signature_origin.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).digest()
        signature = base64.b64encode(signature_sha).decode("utf-8")

        auth_origin = (
            'api_key="{0}", algorithm="hmac-sha256", headers="host date request-line", signature="{1}"'.format(
                self.api_key, signature
            )
        )
        authorization = base64.b64encode(auth_origin.encode("utf-8")).decode("utf-8")

        params = {
            "authorization": authorization,
            "date": date,
            "host": self.host,
        }
        return "wss://{0}{1}?{2}".format(self.host, self.path, urlencode(params))

    def _spark_stream(self, messages):
        url = self._create_signed_url()
        req = {
            "header": {
                "app_id": self.app_id,
                "uid": "luyinji",
            },
            "parameter": {
                "chat": {
                    "domain": self.domain,
                    "temperature": 0.5,
                    "max_tokens": 2048,
                }
            },
            "payload": {
                "message": {
                    "text": messages,
                }
            },
        }

        if _ws_sync_connect is not None:
            ssl_context = ssl.create_default_context()
            with _ws_sync_connect(url, ssl=ssl_context, open_timeout=20) as ws:
                ws.send(json.dumps(req, ensure_ascii=False))
                while True:
                    try:
                        result = ws.recv()
                    except Exception as e:
                        if _WsSyncClosed is not None and isinstance(e, _WsSyncClosed):
                            if getattr(e, "code", None) == 1000:
                                break
                            break
                        msg = str(e)
                        if "close this ws conn" in msg:
                            break
                        raise
                    if not result:
                        break
                    yield from self._parse_spark_result(result)
            return

        if _ws_client is None or not hasattr(_ws_client, "create_connection"):
            raise RuntimeError("No WebSocket client available for Spark API")

        ws = _ws_client.create_connection(
            url,
            sslopt={"cert_reqs": ssl.CERT_REQUIRED},
            timeout=20,
        )
        try:
            ws.send(json.dumps(req, ensure_ascii=False))
            while True:
                try:
                    result = ws.recv()
                except Exception as e:
                    if _WsConnClosed is not None and isinstance(e, _WsConnClosed):
                        break
                    msg = str(e)
                    if "close this ws conn" in msg or "Connection is already closed" in msg:
                        break
                    raise
                if not result:
                    break
                yield from self._parse_spark_result(result)
        finally:
            try:
                ws.close()
            except Exception:
                pass

    def _parse_spark_result(self, result):
        data = json.loads(result)
        header = data.get("header", {})
        code = header.get("code", 0)
        if code != 0:
            message = header.get("message", "")
            raise RuntimeError("Spark error {0}: {1}".format(code, message))

        status = header.get("status")
        payload = data.get("payload", {})
        choices = payload.get("choices", {})
        texts = choices.get("text", [])

        content = ""
        for item in texts:
            content += item.get("content", "")

        finish_reason = "stop" if status == 2 else None

        if content:
            yield _SparkChunk(content, finish_reason)

        if status == 2:
            return
    def generate_stream_response(self, text):
        """
        生成流式AI响应

        参数:
            text: 用户输入的文本

        返回:
            原始流式响应对象
        """
        print("\n[AI请求] 用户输入: {0}".format(text))

        messages = [
            {
                "role": "system",
                "content": (
                    "你现在是一个中文对话机器人，需要和用户进行自然流畅的中文对话。"
                    "直接用简洁自然的中文回答用户的话，不要解释你是什么模型，"
                    "不要添加多余的客套话或格式，只输出回答本身。"
                ),
            },
            {
                "role": "user",
                "content": text,
            },
        ]
        return self._spark_stream(messages)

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

            if content.strip():
                print(" {0}".format(content), end="", flush=True)

            yield {
                "content": content,
                "finished": chunk.choices[0].finish_reason == "stop",
            }

    def generate_chat_stream_response(self, message):
        """生成通用聊天的流式AI响应"""
        print("\n[聊天请求] 用户输入: {0}".format(message))

        messages = [
            {
                "role": "system",
                "content": (
                    "你现在是一个中文对话机器人，需要和用户进行自然流畅的中文对话。"
                    "直接用简洁自然的中文回答用户的话，不要解释你是什么模型，"
                    "不要添加多余的客套话或格式，只输出回答本身。"
                ),
            },
            {
                "role": "user",
                "content": message,
            },
        ]
        return self._spark_stream(messages)
    
    def generate_complete_response(self, text, _unused=""):
        """生成完整的AI响应"""
        print("\n[AI请求] 用户输入: {0}".format(text))

        messages = [
            {
                "role": "system",
                "content": (
                    "你现在是一个中文对话机器人，收到的往往是语音识别之后的文本，"
                    "其中会有大量因为发音相近导致的错别字、遗漏字或多余字。"
                    "你的首要任务是先在脑中把这些错误的字词纠正成最可能的原句，"
                    "再根据纠正后的真实含义来回答用户。"
                    "在纠错时要特别关注常见的口语化指令、诗词名称、课文名称、作者姓名等，"
                    "例如：当用户的语音识别结果为“背下皮发型”时，你需要判断其极大概率是在说"
                    "“背一下《琵琶行》”或“背一下白居易的《琵琶行》”；"
                    "当识别结果为“对象白军艺的批判型”时，你需要判断其极大概率是在说"
                    "“背一下白居易的《琵琶行》”。"
                    "如果你对用户原本想说的话有较大把握（例如超过80%），就直接按照纠正后的意思回答，"
                    "不要照搬错误的识别句子，也不要提到“语音识别错误”之类的说明。"
                    "每一次对话都是单轮对话，不存在后续追问机会。即使用户的表达含糊，你也不能向用户提出澄清问题，"
                    "而是必须根据已有的识别结果做出你认为最可能的理解，并直接给出回答。"
                    "禁止输出任何类似“问题不太清晰”“能否提供更多的上下文信息”“请详细说明”等要求用户重新表述或补充的句子。"
                    "无论如何，你都要自己做出合理猜测并直接作答。"
                    "最终回答时，直接用简洁自然的中文给出内容本身，"
                    "不要解释你是什么模型，也不要添加多余的客套话或格式。"
                    "不能出现问句，给我陈述句"
                ),
            },
            {
                "role": "user",
                "content": text,
            },
        ]

        full_response = ""
        for chunk in self._spark_stream(messages):
            part = chunk.choices[0].delta.content or ""
            full_response += part
        return full_response
