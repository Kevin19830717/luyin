from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application
from django.urls import re_path
from app01.consumers import RecordingConsumer, ESP32Consumer

websocket_urlpatterns = [
    re_path(r'^ws/recordings/$', RecordingConsumer.as_asgi()),
    re_path(r'^ws/esp32/$', ESP32Consumer.as_asgi()),
]