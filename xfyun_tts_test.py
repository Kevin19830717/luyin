import asyncio
import base64
import datetime
import hashlib
import hmac
import json
import os
import re
import ssl
import sys
from urllib.parse import urlencode, urlparse

import websockets


TTS_URL = os.getenv("XFYUN_TTS_URL", "wss://tts-api.xfyun.cn/v2/tts")
APP_ID = os.getenv("XFYUN_APP_ID", "f6980c54")
API_KEY = os.getenv("XFYUN_API_KEY", "2dde251878ea8edc23679082997c1b8e")
API_SECRET = os.getenv("XFYUN_API_SECRET", "ZjU2M2Q1OWUzMWNlYTRlMWZjNzcyY2Fi")

OUT_DIR = os.getenv("XFYUN_TTS_OUT_DIR", os.getcwd())
FILE_PREFIX = os.getenv("XFYUN_TTS_FILE_PREFIX", "讯飞测试文件")
VOICE = os.getenv("XFYUN_TTS_VOICE", "xiaoyan")
SAMPLE_RATE = int(os.getenv("XFYUN_TTS_SAMPLE_RATE", "16000"))
SPEED = int(os.getenv("XFYUN_TTS_SPEED", "50"))
VOLUME = int(os.getenv("XFYUN_TTS_VOLUME", "50"))
PITCH = int(os.getenv("XFYUN_TTS_PITCH", "50"))


def _rfc1123_date() -> str:
    return datetime.datetime.now(datetime.UTC).strftime("%a, %d %b %Y %H:%M:%S GMT")


def _create_signed_url(ws_url: str, api_key: str, api_secret: str) -> str:
    parsed = urlparse(ws_url)
    host = parsed.hostname or ""
    path = parsed.path or "/"
    date = _rfc1123_date()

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


def _next_output_path(out_dir: str, prefix: str, ext: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)\.{re.escape(ext)}$")
    max_id = 0
    for name in os.listdir(out_dir):
        m = pattern.match(name)
        if not m:
            continue
        try:
            n = int(m.group(1))
        except Exception:
            continue
        if n > max_id:
            max_id = n
    next_id = max_id + 1
    filename = f"{prefix}{next_id:02d}.{ext}"
    return os.path.join(out_dir, filename)


async def tts_to_file(text: str, output_path: str) -> str:
    if not text.strip():
        raise ValueError("text is empty")

    signed_url = _create_signed_url(TTS_URL, API_KEY, API_SECRET)
    req = {
        "common": {"app_id": APP_ID},
        "business": {
            "aue": "lame",
            "auf": f"audio/L16;rate={SAMPLE_RATE}",
            "vcn": VOICE,
            "tte": "utf8",
            "speed": SPEED,
            "volume": VOLUME,
            "pitch": PITCH,
        },
        "data": {
            "status": 2,
            "text": base64.b64encode(text.encode("utf-8")).decode("utf-8"),
        },
    }

    ssl_context = ssl.create_default_context()
    audio_chunks: list[bytes] = []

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
                audio_chunks.append(base64.b64decode(audio_b64))
            if payload.get("status") == 2:
                break

    audio_data = b"".join(audio_chunks)
    if not audio_data:
        raise RuntimeError("empty audio")

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "wb") as f:
        f.write(audio_data)
    return output_path


def _require_env() -> list[str]:
    missing = []
    if not APP_ID:
        missing.append("XFYUN_APP_ID")
    if not API_KEY:
        missing.append("XFYUN_API_KEY")
    if not API_SECRET:
        missing.append("XFYUN_API_SECRET")
    return missing


def main() -> int:
    print(f"python: {sys.executable}")
    print(f"websockets: {getattr(websockets, '__version__', 'unknown')}")
    print(f"url: {TTS_URL}")
    print(f"out_dir: {OUT_DIR}")

    missing = _require_env()
    if missing:
        print("缺少环境变量: " + ", ".join(missing))
        return 2

    if len(sys.argv) > 1:
        text = " ".join(sys.argv[1:]).strip()
        output_path = _next_output_path(OUT_DIR, FILE_PREFIX, "mp3")
        print(f"生成中: {os.path.basename(output_path)}")
        asyncio.run(tts_to_file(text, output_path))
        print(f"生成成功: {output_path}")
        return 0

    while True:
        try:
            text = input("请输入要合成的文字(直接回车退出)：").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0

        if not text:
            return 0

        output_path = _next_output_path(OUT_DIR, FILE_PREFIX, "mp3")
        print(f"生成中: {os.path.basename(output_path)}")
        try:
            asyncio.run(tts_to_file(text, output_path))
        except Exception as e:
            print(f"生成失败: {e}")
            continue
        print(f"生成成功: {output_path}")


if __name__ == "__main__":
    raise SystemExit(main())
