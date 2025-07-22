import os
import threading
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from app01.file_watcher.watcher import initialize_watcher

# 确保这行代码在最前面
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'luyinji.settings')

# 获取 WSGI 应用
django_asgi_app = get_asgi_application()

# 动态导入 WebSocket 路由，防止循环引用
from app01.consumers import RecordingConsumer
from django.urls import re_path

websocket_urlpatterns = [
    re_path(r"^ws/recordings/$", RecordingConsumer.as_asgi()),
]


application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": AuthMiddlewareStack(
        URLRouter(websocket_urlpatterns)
    ),
})

# 启动监听线程
def run_watcher():
    try:
        initialize_watcher()
    except Exception as e:
        print(f"File watcher failed: {e}")

watcher_thread = threading.Thread(target=run_watcher, daemon=True)
watcher_thread.start()