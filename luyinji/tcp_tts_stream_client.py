import socket
import struct
import json
import subprocess
import sys
import os

SERVER_HOST = "172.31.202.250"
SERVER_PORT = 8888

MSG_TYPE_REGISTER = 1
MSG_TYPE_AUDIO = 2
MSG_TYPE_ACK = 3
MSG_TYPE_HEARTBEAT = 4
MSG_TYPE_AI_TEXT = 6
MSG_TYPE_TTS_AUDIO = 7
MSG_TYPE_ERROR = 255


def recv_exact(sock, size):
    buf = b""
    while len(buf) < size:
        chunk = sock.recv(size - len(buf))
        if not chunk:
            raise ConnectionError("socket closed")
        buf += chunk
    return buf


def spawn_ffplay():
    try:
        ffplay_path = os.path.join(
            r"C:\Users\Kevin\Desktop\python\pythonProject7\ffmpeg-master-latest-win64-gpl-shared",
            "bin",
            "ffplay.exe",
        )
        p = subprocess.Popen(
            [ffplay_path, "-nodisp", "-autoexit", "-loglevel", "quiet", "-i", "pipe:0"],
            stdin=subprocess.PIPE,
        )
        return p
    except Exception as e:
        print(f"spawn ffplay failed: {e}", flush=True)
        return None


def main():
    print("tcp_tts_stream_client start", flush=True)
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((SERVER_HOST, SERVER_PORT))
    print(f"connected to {SERVER_HOST}:{SERVER_PORT}", flush=True)

    player = spawn_ffplay()
    total_tts_bytes = 0

    try:
        while True:
            header = recv_exact(sock, 5)
            length = struct.unpack(">I", header[:4])[0]
            msg_type = header[4]

            body = recv_exact(sock, length)

            if msg_type == MSG_TYPE_AI_TEXT:
                try:
                    text = body.decode("utf-8")
                    data = json.loads(text)
                except Exception:
                    data = {}
                print(f"[AI_TEXT] {data}")
            elif msg_type == MSG_TYPE_TTS_AUDIO:
                total_tts_bytes += len(body)
                print(f"[TTS_CHUNK] bytes={len(body)}, total={total_tts_bytes}")
                if player and player.stdin:
                    try:
                        player.stdin.write(body)
                        player.stdin.flush()
                    except BrokenPipeError:
                        print("ffplay pipe closed")
                        player = None
            elif msg_type == MSG_TYPE_ERROR:
                try:
                    text = body.decode("utf-8")
                    data = json.loads(text)
                except Exception:
                    data = {}
                print(f"[ERROR] {data}")
            else:
                print(f"[UNKNOWN msg_type={msg_type}] len={length}")
    finally:
        try:
            sock.close()
        except Exception:
            pass
        if player and player.stdin:
            try:
                player.stdin.close()
            except Exception:
                pass


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        import traceback

        print(f"client error: {e}", file=sys.stderr, flush=True)
        traceback.print_exc()
