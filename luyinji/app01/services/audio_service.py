import os
import io
import wave
import struct
import tempfile
import subprocess
import shutil
from pathlib import Path
import numpy as np
import whisper
from django.conf import settings
import contextlib
import asyncio
import base64
import datetime
import hashlib
import hmac
import ssl
import json
import time
import random
import string
import requests
from urllib.parse import urlencode, quote
try:
    import opencc
except ImportError:
    opencc = None

try:
    import opuslib
except ImportError:
    opuslib = None
except Exception as e:
    # Handle case where opuslib is installed but Opus library is missing
    print(f"Warning: opuslib导入失败: {e}")
    print("OPUS音频支持将被禁用。如需启用，请安装libopus系统库。")
    opuslib = None

class AudioService:
    _model = None
    _ffmpeg_ready = False
    _ffmpeg_exe = None

    @classmethod
    def _resolve_ffmpeg_exe(cls):
        if cls._ffmpeg_exe:
            return cls._ffmpeg_exe

        current_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
        candidates = [
            os.path.join(current_dir, 'ffmpeg-master-latest-win64-gpl-shared', 'bin', 'ffmpeg.exe'),
            os.path.join(current_dir, 'luyin_tmp', 'ffmpeg-master-latest-win64-gpl-shared', 'bin', 'ffmpeg.exe'),
        ]
        for p in candidates:
            if os.path.exists(p):
                cls._ffmpeg_exe = p
                return cls._ffmpeg_exe

        return None

    @classmethod
    def _ensure_ffmpeg(cls):
        if cls._ffmpeg_ready:
            return
        if shutil.which("ffmpeg") is not None:
            cls._ffmpeg_ready = True
            return

        ffmpeg_exe = cls._resolve_ffmpeg_exe()
        if ffmpeg_exe:
            ffmpeg_dir = os.path.dirname(ffmpeg_exe)
            os.environ["PATH"] = ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")

        cls._ffmpeg_ready = True

    @classmethod
    def get_model(cls):
        if cls._model is None:
            cls._ensure_ffmpeg()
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
            self._ensure_ffmpeg()
            audio = whisper.load_audio(audio_path)
            return self._transcribe_audio_array(audio, 16000)
        except Exception as e:
            print(f"Whisper转写错误: {e}")
            return ""

    def process_pcm_stream(self, pcm_data, sample_rate=16000, channels=1, sample_width=2):
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_wav:
                temp_wav_path = temp_wav.name
            try:
                with wave.open(temp_wav_path, "wb") as wf:
                    wf.setnchannels(channels)
                    wf.setsampwidth(sample_width)
                    wf.setframerate(sample_rate)
                    wf.writeframes(pcm_data if isinstance(pcm_data, (bytes, bytearray)) else bytes(pcm_data))
                return self.convert_to_text(temp_wav_path)
            finally:
                if os.path.exists(temp_wav_path):
                    os.remove(temp_wav_path)
        except Exception as e:
            print(f"PCM流处理错误: {e}")
            return ""

    def process_opus_stream(self, opus_data, sample_rate=16000):
        """
        处理OPUS编码的音频流
        ESP32-S3可能使用OPUS编码来减少传输数据量
        """
        try:
            if not opuslib:
                print("Warning: OPUS库不可用，使用ffmpeg进行解码")
                # 如果opuslib不可用，回退到使用ffmpeg处理
                return self._process_opus_with_ffmpeg(opus_data, sample_rate)

            # 使用opuslib直接解码（如果可用）
            try:
                # 这里可以添加直接使用opuslib解码的代码
                # 但目前我们使用ffmpeg作为主要方法，因为更稳定
                return self._process_opus_with_ffmpeg(opus_data, sample_rate)
            except Exception as opus_error:
                error_msg = str(opus_error).encode('utf-8').decode('utf-8', errors='ignore')
                print(f"opuslib解码失败，使用ffmpeg: {error_msg}")
                return self._process_opus_with_ffmpeg(opus_data, sample_rate)

        except Exception as e:
            error_msg = str(e).encode('utf-8').decode('utf-8', errors='ignore')
            print(f"OPUS流处理错误: {error_msg}")
            return ""

    def _process_opus_with_ffmpeg(self, opus_data, sample_rate=16000):
        """使用ffmpeg处理OPUS数据（备用方法）"""
        try:
            # 创建临时文件来处理OPUS数据
            with tempfile.NamedTemporaryFile(suffix='.opus', delete=False) as temp_opus:
                temp_opus.write(opus_data)
                temp_opus_path = temp_opus.name

            try:
                # 使用ffmpeg将OPUS转换为WAV
                wav_path = self._convert_opus_to_wav(temp_opus_path, sample_rate)
                if wav_path and os.path.exists(wav_path):
                    text = self.convert_to_text(wav_path)
                    os.remove(wav_path)  # 清理临时文件
                    return text
                else:
                    return ""
            finally:
                # 清理临时OPUS文件
                if os.path.exists(temp_opus_path):
                    os.remove(temp_opus_path)

        except Exception as e:
            print(f"FFmpeg OPUS处理错误: {e}")
            return ""

    def process_audio_stream(self, audio_data, format_type='pcm', **kwargs):
        """
        统一的音频流处理接口
        format_type: 'pcm', 'opus', 'wav', 'raw'
        """
        if format_type.lower() == 'pcm':
            return self.process_pcm_stream(audio_data, **kwargs)
        elif format_type.lower() == 'opus':
            return self.process_opus_stream(audio_data, **kwargs)
        elif format_type.lower() == 'wav':
            return self._process_wav_data(audio_data)
        elif format_type.lower() == 'raw':
            return self.process_pcm_stream(audio_data, **kwargs)
        else:
            raise ValueError(f"不支持的音频格式: {format_type}")

    def _process_wav_data(self, wav_data):
        try:
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as temp_wav:
                temp_wav.write(wav_data)
                temp_wav_path = temp_wav.name
            try:
                return self.convert_to_text(temp_wav_path)
            finally:
                if os.path.exists(temp_wav_path):
                    os.remove(temp_wav_path)
        except Exception as e:
            print(f"WAV数据处理错误: {e}")
            return ""

    def _transcribe_audio_array(self, audio_array, sample_rate):
        """使用Whisper转写音频数组"""
        try:
            model = self.get_model()
            # Whisper期望的输入格式
            result = model.transcribe(audio_array, fp16=False, language="zh")
            text = result["text"]

            # 繁简转换
            if opencc:
                try:
                    converter = opencc.OpenCC('t2s')
                    text = converter.convert(text)
                except Exception as e:
                    print(f"繁简转换错误: {e}")

            return text.strip()
        except Exception as e:
            print(f"音频数组转写错误: {e}")
            return ""

    def _convert_opus_to_wav(self, opus_path, sample_rate=16000):
        """使用ffmpeg将OPUS转换为WAV"""
        try:
            wav_path = opus_path.replace('.opus', '.wav')
            self._ensure_ffmpeg()
            ffmpeg_path = self._resolve_ffmpeg_exe() or "ffmpeg"

            ffmpeg_cmd = [
                ffmpeg_path,
                '-i', opus_path,
                '-ar', str(sample_rate),
                '-ac', '1',  # 单声道
                '-f', 'wav',
                wav_path
            ]

            result = subprocess.run(ffmpeg_cmd, capture_output=True, text=True)
            if result.returncode == 0:
                return wav_path
            else:
                print(f"FFmpeg转换失败: {result.stderr}")
                return None
        except Exception as e:
            print(f"OPUS到WAV转换错误: {e}")
            return None


class IflyAsrClient:
    def __init__(self, app_id, access_key_id, access_key_secret, base_url, language):
        self.app_id = app_id
        self.access_key_id = access_key_id
        self.access_key_secret = access_key_secret
        self.base_url = (base_url or "https://office-api-ist-dx.iflyaisol.com").rstrip("/")
        self.language = language or "autodialect"

    def _now_str(self):
        return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S+0800")

    def _random_str(self, length=16):
        alphabet = string.ascii_letters + string.digits
        return "".join(random.choice(alphabet) for _ in range(length))

    def _build_signature(self, params):
        items = []
        for k in sorted(params.keys()):
            if k == "signature":
                continue
            v = params[k]
            if v is None:
                continue
            v_str = str(v)
            if v_str == "":
                continue
            items.append(f"{quote(k, safe='')}={quote(v_str, safe='')}")
        base_string = "&".join(items)
        digest = hmac.new(
            self.access_key_secret.encode("utf-8"),
            base_string.encode("utf-8"),
            hashlib.sha1,
        ).digest()
        return base64.b64encode(digest).decode("utf-8")

    def _upload(self, file_path, duration_ms):
        with open(file_path, "rb") as f:
            data = f.read()
        file_size = len(data)
        file_name = os.path.basename(file_path)
        params = {
            "appId": self.app_id,
            "accessKeyId": self.access_key_id,
            "dateTime": self._now_str(),
            "signatureRandom": self._random_str(),
            "fileSize": str(file_size),
            "fileName": file_name,
            "duration": str(int(duration_ms)),
            "language": self.language,
        }
        signature = self._build_signature(params)
        url = f"{self.base_url}/v2/upload?{urlencode(params)}"
        headers = {
            "Content-Type": "application/octet-stream",
            "signature": signature,
        }
        resp = requests.post(url, headers=headers, data=data, timeout=30)
        resp.raise_for_status()
        body = resp.json()
        if body.get("code") != "000000":
            raise RuntimeError(f"Ifly upload error: {body}")
        content = body.get("content", {})
        order_info = content.get("orderInfo") or {}
        order_id = order_info.get("orderId") or content.get("orderId")
        if not order_id:
            raise RuntimeError(f"Ifly upload no orderId: {body}")
        estimate = content.get("taskEstimateTime") or 0
        return order_id, int(estimate)

    def _get_result_once(self, order_id):
        params = {
            "appId": self.app_id,
            "accessKeyId": self.access_key_id,
            "dateTime": self._now_str(),
            "signatureRandom": self._random_str(),
            "orderId": order_id,
        }
        signature = self._build_signature(params)
        url = f"{self.base_url}/v2/getResult?{urlencode(params)}"
        headers = {"signature": signature}
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        body = resp.json()
        if body.get("code") != "000000":
            raise RuntimeError(f"Ifly getResult error: {body}")
        content = body.get("content", {})
        order_info = content.get("orderInfo") or {}
        status = order_info.get("status")
        order_result = content.get("orderResult") or ""
        if not order_result:
            return status, ""
        text = self._extract_text_from_order_result(order_result)
        return status, text

    def _extract_text_from_order_result(self, order_result):
        try:
            outer = json.loads(order_result)
        except Exception:
            return str(order_result)
        lattice = outer.get("lattice") or []
        texts = []
        for item in lattice:
            json_1best = item.get("json_1best")
            if not json_1best:
                continue
            try:
                inner = json.loads(json_1best)
            except Exception:
                continue
            st = inner.get("st") or {}
            for rt in st.get("rt", []):
                for ws in rt.get("ws", []):
                    for cw in ws.get("cw", []):
                        w = cw.get("w")
                        if w:
                            texts.append(w)
        return "".join(texts).strip()

    def transcribe_file(self, file_path, timeout=300):
        duration_ms = 0
        try:
            with contextlib.closing(wave.open(file_path, "rb")) as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                if rate > 0:
                    duration_ms = int(frames / float(rate) * 1000)
        except Exception:
            try:
                size = os.path.getsize(file_path)
                duration_ms = int(size / (16000 * 2) * 1000)
            except Exception:
                duration_ms = 60000
        order_id, estimate = self._upload(file_path, duration_ms or 60000)
        start = time.time()
        wait = max(2, min(estimate / 1000.0, 10))
        time.sleep(wait)
        while True:
            status, text = self._get_result_once(order_id)
            if status == 3 and text:
                return text
            if status == -1:
                raise RuntimeError("Ifly ASR failed")
            if time.time() - start > timeout:
                raise RuntimeError("Ifly ASR timeout")
            time.sleep(3)


class SparkIatClient:
    def __init__(self):
        self.ws_url = "wss://iat.cn-huabei-1.xf-yun.com/v1"
        self.app_id = getattr(settings, "SPARK_APP_ID", "")
        self.api_key = getattr(settings, "SPARK_API_KEY", "")
        self.api_secret = getattr(settings, "SPARK_API_SECRET", "")

    def _rfc1123_date(self):
        return datetime.datetime.now(datetime.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")

    def _create_signed_url(self):
        from urllib.parse import urlencode, urlparse
        parsed = urlparse(self.ws_url)
        host = parsed.hostname or ""
        path = parsed.path or "/"
        date = self._rfc1123_date()
        signature_origin = f"host: {host}\n" f"date: {date}\n" f"GET {path} HTTP/1.1"
        signature_sha = hmac.new(
            self.api_secret.encode("utf-8"),
            signature_origin.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).digest()
        signature_sha_base64 = base64.b64encode(signature_sha).decode("utf-8")
        authorization_origin = (
            f'api_key="{self.api_key}", algorithm="hmac-sha256", '
            f'headers="host date request-line", signature="{signature_sha_base64}"'
        )
        authorization = base64.b64encode(authorization_origin.encode("utf-8")).decode("utf-8")
        query = urlencode({"authorization": authorization, "date": date, "host": host})
        return f"{self.ws_url}?{query}"

    async def _transcribe_async(self, file_path):
        if websockets is None:
            raise RuntimeError("websockets not available for Spark IAT")
        if not self.app_id or not self.api_key or not self.api_secret:
            raise RuntimeError("Spark IAT credentials not configured")

        signed_url = self._create_signed_url()

        try:
            with contextlib.closing(wave.open(file_path, "rb")) as wf:
                frames = wf.getnframes()
                audio_data = wf.readframes(frames)
        except Exception:
            with open(file_path, "rb") as f:
                audio_data = f.read()

        frame_size = 1280

        header = {
            "app_id": self.app_id,
        }
        parameter = {
            "iat": {
                "domain": "slm",
                "language": "mul_cn",
                "accent": "mandarin",
            }
        }

        ssl_context = ssl.create_default_context()
        result_texts = []

        async with websockets.connect(signed_url, ssl=ssl_context) as ws:
            first_chunk = audio_data[:frame_size]
            await ws.send(
                json.dumps(
                    {
                        "header": {"app_id": self.app_id, "status": 0},
                        "parameter": parameter,
                        "payload": {
                            "audio": {
                                "audio": base64.b64encode(first_chunk).decode("utf-8"),
                                "encoding": "raw",
                                "status": 0,
                            }
                        },
                    },
                    ensure_ascii=False,
                )
            )

            idx = frame_size
            while idx < len(audio_data):
                chunk = audio_data[idx: idx + frame_size]
                idx += frame_size
                status = 1 if idx < len(audio_data) else 2
                await ws.send(
                    json.dumps(
                        {
                            "header": {"app_id": self.app_id, "status": status},
                            "parameter": parameter if status == 1 else {},
                            "payload": {
                                "audio": {
                                    "audio": base64.b64encode(chunk).decode("utf-8"),
                                    "encoding": "raw",
                                    "status": status,
                                }
                            },
                        },
                        ensure_ascii=False,
                    )
                )
                if status == 2:
                    break

            while True:
                msg = await ws.recv()
                if not msg:
                    break
                data = json.loads(msg)
                code = data.get("code", 0)
                if code != 0:
                    raise RuntimeError(f"Spark IAT error {code}: {data.get('message', '')}")
                payload = data.get("payload") or {}
                result = payload.get("result") or {}
                ws_list = []
                for ws_item in result.get("ws", []):
                    for cw in ws_item.get("cw", []):
                        w = cw.get("w")
                        if w:
                            ws_list.append(w)
                if ws_list:
                    result_texts.append("".join(ws_list))
                if data.get("status") == 2 or result.get("ls") == 1:
                    break

        return "".join(result_texts).strip()

    def transcribe_file(self, file_path):
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop and loop.is_running():
            raise RuntimeError("SparkIatClient cannot be called from running event loop")
        return asyncio.run(self._transcribe_async(file_path))

    def _process_wav_data(self, wav_data):
        """处理WAV格式的音频数据"""
        try:
            # 将WAV数据写入临时文件
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as temp_wav:
                temp_wav.write(wav_data)
                temp_wav_path = temp_wav.name

            try:
                text = self.convert_to_text(temp_wav_path)
                return text
            finally:
                if os.path.exists(temp_wav_path):
                    os.remove(temp_wav_path)
        except Exception as e:
            print(f"WAV数据处理错误: {e}")
            return ""

    def process_opus_stream_and_save(self, opus_data, sample_rate=16000, output_path=None):
        """
        处理OPUS音频流，解码并保存为WAV文件，然后进行语音转文字

        参数:
            opus_data: OPUS编码的音频数据
            sample_rate: 采样率
            output_path: 输出WAV文件路径

        返回:
            识别出的文字内容
        """
        try:
            print("开始OPUS解码流程...")

            # 创建临时OPUS文件
            with tempfile.NamedTemporaryFile(suffix='.opus', delete=False) as temp_opus:
                temp_opus.write(opus_data)
                temp_opus_path = temp_opus.name

            try:
                print(f"创建临时OPUS文件: {temp_opus_path}")

                # 使用ffmpeg将OPUS转换为WAV
                wav_path = self._convert_opus_to_wav(temp_opus_path, sample_rate)
                if wav_path and os.path.exists(wav_path):
                    print(f"OPUS解码为WAV成功: {wav_path}")

                    # 如果指定了输出路径，复制文件到指定位置
                    if output_path:
                        import shutil
                        shutil.copy2(wav_path, output_path)
                        print(f"文件已保存到指定位置: {output_path}")
                        # 清理临时WAV文件
                        os.remove(wav_path)
                        wav_path = output_path

                    # 进行语音转文字
                    print("开始语音转文字...")
                    text = self.convert_to_text(wav_path)
                    print(f"语音转文字完成: '{text}'")

                    return text
                else:
                    print("OPUS解码失败")
                    return ""

            finally:
                # 清理临时OPUS文件
                if os.path.exists(temp_opus_path):
                    os.remove(temp_opus_path)
                    print(f"清理临时OPUS文件: {temp_opus_path}")

        except Exception as e:
            error_msg = str(e).encode('utf-8').decode('utf-8', errors='ignore')
            print(f"OPUS流处理和保存错误: {error_msg}")
            return ""


try:
    import websockets
except ImportError:
    websockets = None


def _tts_rfc1123_date():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")


def _tts_create_signed_url(ws_url, api_key, api_secret):
    from urllib.parse import urlencode, urlparse
    parsed = urlparse(ws_url)
    host = parsed.hostname or ""
    path = parsed.path or "/"
    date = _tts_rfc1123_date()
    signature_origin = f"host: {host}\n" f"date: {date}\n" f"GET {path} HTTP/1.1"
    signature_sha = hmac.new(
        api_secret.encode("utf-8"),
        signature_origin.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).digest()
    signature_sha_base64 = base64.b64encode(signature_sha).decode("utf-8")
    authorization_origin = (
        f'api_key="{api_key}", algorithm="hmac-sha256", '
        f'headers="host date request-line", signature="{signature_sha_base64}"'
    )
    authorization = base64.b64encode(authorization_origin.encode("utf-8")).decode("utf-8")
    query = urlencode({"authorization": authorization, "date": date, "host": host})
    return f"{ws_url}?{query}"


class XfyunTTSService:
    def __init__(self):
        self.url = getattr(settings, "XFYUN_TTS_URL", os.getenv("XFYUN_TTS_URL", "wss://tts-api.xfyun.cn/v2/tts"))
        self.app_id = getattr(settings, "XFYUN_APP_ID", os.getenv("XFYUN_APP_ID", ""))
        self.api_key = getattr(settings, "XFYUN_API_KEY", os.getenv("XFYUN_API_KEY", ""))
        self.api_secret = getattr(settings, "XFYUN_API_SECRET", os.getenv("XFYUN_API_SECRET", ""))
        self.voice = getattr(settings, "XFYUN_TTS_VOICE", os.getenv("XFYUN_TTS_VOICE", "xiaoyan"))
        self.sample_rate = int(getattr(settings, "XFYUN_TTS_SAMPLE_RATE", os.getenv("XFYUN_TTS_SAMPLE_RATE", "16000")))
        self.speed = int(getattr(settings, "XFYUN_TTS_SPEED", os.getenv("XFYUN_TTS_SPEED", "50")))
        self.volume = int(getattr(settings, "XFYUN_TTS_VOLUME", os.getenv("XFYUN_TTS_VOLUME", "50")))
        self.pitch = int(getattr(settings, "XFYUN_TTS_PITCH", os.getenv("XFYUN_TTS_PITCH", "50")))

    def _ensure_client(self):
        if websockets is None:
            raise RuntimeError("websockets not available for XFYUN TTS")

    async def _tts_stream_async(self, text, on_chunk=None):
        self._ensure_client()
        if not text.strip():
            raise ValueError("text is empty")
        if not self.app_id or not self.api_key or not self.api_secret:
            raise RuntimeError("XFYUN TTS credentials not configured")
        signed_url = _tts_create_signed_url(self.url, self.api_key, self.api_secret)
        req = {
            "common": {"app_id": self.app_id},
            "business": {
                "aue": "lame",
                "sfl": 1,
                "auf": f"audio/L16;rate={self.sample_rate}",
                "vcn": self.voice,
                "tte": "utf8",
                "speed": self.speed,
                "volume": self.volume,
                "pitch": self.pitch,
            },
            "data": {
                "status": 2,
                "text": base64.b64encode(text.encode("utf-8")).decode("utf-8"),
            },
        }
        ssl_context = ssl.create_default_context()
        audio_chunks = []
        async with websockets.connect(signed_url, ssl=ssl_context) as ws:
            await ws.send(json.dumps(req, ensure_ascii=False))
            while True:
                msg = await ws.recv()
                if not msg:
                    break
                data = json.loads(msg)
                code = data.get("code", 0)
                if code != 0:
                    raise RuntimeError(f"TTS error {code}: {data.get('message', '')}")
                payload = data.get("data", {})
                audio_b64 = payload.get("audio")
                if audio_b64:
                    chunk = base64.b64decode(audio_b64)
                    audio_chunks.append(chunk)
                    if on_chunk is not None:
                        on_chunk(chunk)
                if payload.get("status") == 2:
                    break
        audio_data = b"".join(audio_chunks)
        if not audio_data:
            raise RuntimeError("empty audio from TTS")
        return audio_data

    def tts_to_file(self, text, output_path, on_chunk=None):
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop and loop.is_running():
            raise RuntimeError("tts_to_file cannot be called from a running event loop")
        audio_data = asyncio.run(self._tts_stream_async(text, on_chunk=on_chunk))
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(audio_data)
        return output_path
