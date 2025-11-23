from django.urls import path
from . import views

urlpatterns = [
    # ESP32智能对话机器人API
    path('api/esp32/audio-stream/', views.esp32_audio_stream, name='esp32_audio_stream'),
    path('api/esp32/ai-chat/', views.esp32_ai_chat, name='esp32_ai_chat'),

    # TCP服务器相关API
    path('api/esp32/tcp-status/', views.esp32_tcp_status, name='esp32_tcp_status'),
    path('api/esp32/tcp-broadcast/', views.esp32_tcp_broadcast, name='esp32_tcp_broadcast'),
]