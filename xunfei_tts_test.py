import base64
import datetime
import hashlib
import hmac
import json
import os
import sys
import uuid
from urllib.parse import urlencode, urlparse

import websockets


APP_ID = "f6980c54"
API_SECRET = "ZjU2M2Q1OWUzMWNlYTRlMWZjNzcyY2Fi"
API_KEY = "2dde251878ea8edc23679082997c1b8e"

TTS_WS_URL = "wss://tts-api.xfyun.cn/v2/tts"

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "xunfei_tts")


def _rfc1123_date() -> str:
    return datetime.datetime.now(datetime.UTC).strftime("%a, %d %b %Y %H:%M:%S GMT")


def _create_signed_url(ws_url: str) -> str:
    parsed = urlparse(ws_url)
    host = parsed.hostname or ""
    path = parsed.path or "/v2/tts"
    date = _rfc1123_date()

    text = f"host: {host}\n" f"date: {date}\n" f"GET {path} HTTP/1.1"
    digest = hmac.new(
        API_SECRET.encode("utf-8"),
        text.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).digest()
    signature = base64.b64encode(digest).decode("utf-8")

    auth_origin = (
        f'api_key="{API_KEY}", algorithm="hmac-sha256", '
        f'headers="host date request-line", signature="{signature}"'
    )
    authorization = base64.b64encode(auth_origin.encode("utf-8")).decode("utf-8")

    params = {
        "authorization": authorization,
        "date": date,
        "host": host,
    }
    return f"{ws_url}?{urlencode(params)}"


def _next_output_path() -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    base_name = "讯飞测试文件"
    ext = ".wav"
    i = 1
    while True:
        filename = f"{base_name}{i:02d}{ext}"
        path = os.path.join(OUTPUT_DIR, filename)
        if not os.path.exists(path):
            return path
        i += 1


async def synthesize(text: str) -> str:
    url = _create_signed_url(TTS_WS_URL)
    out_path = _next_output_path()

    common = {"app_id": APP_ID}
    business = {
        "aue": "lame",
        "sfl": 1,
        "tte": "utf8",
        "vcn": "xiaoyan",
        "speed": 50,
        "pitch": 50,
        "volume": 50,
    }
    data = {
        "status": 2,
        "text": base64.b64encode(text.encode("utf-8")).decode("utf-8"),
    }
    req = {"common": common, "business": business, "data": data}

    audio_chunks: list[bytes] = []

    async with websockets.connect(url) as ws:
        await ws.send(json.dumps(req))
        while True:
            resp_raw = await ws.recv()
            if not resp_raw:
                break
            resp = json.loads(resp_raw)
            code = resp.get("code", 0)
            if code != 0:
                raise RuntimeError("TTS error {0}: {1}".format(code, resp.get("message", "")))

            data_block = resp.get("data", {})
            audio_b64 = data_block.get("audio")
            status = data_block.get("status")
            if audio_b64:
                audio_chunks.append(base64.b64decode(audio_b64))
            if status == 2:
                break

    if not audio_chunks:
        raise RuntimeError("No audio data received from TTS")

    with open(out_path, "wb") as f:
        for chunk in audio_chunks:
            f.write(chunk)

    return out_path


def main():
    if not APP_ID or not API_SECRET or not API_KEY:
        print("请先在 xunfei_tts_test.py 中填写 APP_ID / API_SECRET / API_KEY")
        sys.exit(1)

    if len(sys.argv) > 1:
        text = " ".join(sys.argv[1:])
    else:
        text = input("请输入要合成的文字: ").strip()
    if not text:
        print("没有输入文字，已退出")
        return

    import asyncio

    path = asyncio.run(synthesize(text))
    print("合成完成，文件路径:")
    print(path)


if __name__ == "__main__":
    main()

