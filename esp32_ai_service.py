import asyncio
import base64
import datetime
import hashlib
import hmac
import json
import os
import ssl
import sys
from urllib.parse import urlencode, urlparse

import websockets


SPARKAI_URL = os.getenv("SPARKAI_URL", "wss://spark-api.xf-yun.com/v3.5/chat")
SPARKAI_APP_ID = os.getenv("SPARKAI_APP_ID", "")
SPARKAI_API_SECRET = os.getenv("SPARKAI_API_SECRET", "")
SPARKAI_API_KEY = os.getenv("SPARKAI_API_KEY", "")
SPARKAI_DOMAIN = os.getenv("SPARKAI_DOMAIN", "generalv3.5")
SPARKAI_UID = os.getenv("SPARKAI_UID", "esp32-test")
SPARKAI_PROMPT = os.getenv("SPARKAI_PROMPT", "").strip()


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


async def spark_test(prompt: str) -> str:
    signed_url = _create_signed_url(SPARKAI_URL, SPARKAI_API_KEY, SPARKAI_API_SECRET)
    req = {
        "header": {"app_id": SPARKAI_APP_ID, "uid": SPARKAI_UID},
        "parameter": {
            "chat": {
                "domain": SPARKAI_DOMAIN,
                "temperature": 0.5,
                "max_tokens": 2048,
            }
        },
        "payload": {
            "message": {
                "text": [
                    {"role": "user", "content": prompt},
                ]
            }
        },
    }

    ssl_context = ssl.create_default_context()
    output_chunks: list[str] = []

    async with websockets.connect(signed_url, ssl=ssl_context) as ws:
        await ws.send(json.dumps(req, ensure_ascii=False))
        while True:
            msg = await ws.recv()
            if not msg:
                break
            data = json.loads(msg)
            header = data.get("header", {})
            code = header.get("code", 0)
            if code != 0:
                raise RuntimeError(f"Spark error {code}: {header.get('message', '')}")

            status = header.get("status")
            payload = data.get("payload", {})
            choices = payload.get("choices", {})
            texts = choices.get("text", [])
            content = "".join(item.get("content", "") for item in texts)
            if content:
                sys.stdout.write(content)
                sys.stdout.flush()
                output_chunks.append(content)
            if status == 2:
                break

    return "".join(output_chunks)


def _require_env():
    missing = []
    if not SPARKAI_APP_ID:
        missing.append("SPARKAI_APP_ID")
    if not SPARKAI_API_KEY:
        missing.append("SPARKAI_API_KEY")
    if not SPARKAI_API_SECRET:
        missing.append("SPARKAI_API_SECRET")
    return missing


def _load_from_django_settings() -> bool:
    global SPARKAI_APP_ID, SPARKAI_API_KEY, SPARKAI_API_SECRET, SPARKAI_DOMAIN, SPARKAI_URL

    base_dir = os.path.dirname(os.path.abspath(__file__))
    django_root = os.path.join(base_dir, "luyinji")
    if not os.path.isdir(django_root):
        return False
    if django_root not in sys.path:
        sys.path.insert(0, django_root)

    try:
        from luyinji import settings as dj_settings
    except Exception:
        return False

    if not SPARKAI_APP_ID:
        SPARKAI_APP_ID = getattr(dj_settings, "SPARK_APP_ID", "") or SPARKAI_APP_ID
    if not SPARKAI_API_KEY:
        SPARKAI_API_KEY = getattr(dj_settings, "SPARK_API_KEY", "") or SPARKAI_API_KEY
    if not SPARKAI_API_SECRET:
        SPARKAI_API_SECRET = getattr(dj_settings, "SPARK_API_SECRET", "") or SPARKAI_API_SECRET
    if SPARKAI_DOMAIN == "generalv3.5":
        SPARKAI_DOMAIN = getattr(dj_settings, "SPARK_DOMAIN", SPARKAI_DOMAIN) or SPARKAI_DOMAIN

    host = getattr(dj_settings, "SPARK_API_HOST", "spark-api.xf-yun.com") or "spark-api.xf-yun.com"
    path = getattr(dj_settings, "SPARK_API_PATH", "/v3.5/chat") or "/v3.5/chat"
    if SPARKAI_URL == "wss://spark-api.xf-yun.com/v3.5/chat":
        SPARKAI_URL = f"wss://{host}{path}"

    return True


if __name__ == "__main__":
    print(f"python: {sys.executable}")
    print(f"websockets: {getattr(websockets, '__version__', 'unknown')}")

    _load_from_django_settings()
    missing = _require_env()
    if missing:
        print("缺少环境变量: " + ", ".join(missing))
        print("PowerShell 示例：")
        print('$env:SPARKAI_APP_ID="xxx"; $env:SPARKAI_API_KEY="xxx"; $env:SPARKAI_API_SECRET="xxx"')
        raise SystemExit(2)

    prompt = SPARKAI_PROMPT or (sys.argv[1] if len(sys.argv) > 1 else "你好，请用一句话自我介绍。")
    print("prompt:", prompt)
    print("assistant:", end=" ")
    text = asyncio.run(spark_test(prompt))
    print()
    print("done, chars:", len(text))
