from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.core.exceptions import ValidationError
from django.shortcuts import render, redirect
from django.utils import timezone
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
# TCP服务器导入
from .tcp_server import get_tcp_server
from .models import Recording, User, SpeechToText, AIChatHistory, RecordingMemo
from .services.ai_service import AIService
from .services.conversation_service import conversation_service
from .services.audio_service import AudioService
import json
import os
import logging
from uuid import uuid4

audio_service = AudioService()
ai_service = AIService()

# 内存存储对话上下文（生产环境应改用Redis）
chat_sessions = {}

# 简单的session管理
user_sessions = {}


# ESP32智能对话机器人相关API
@csrf_exempt
def esp32_audio_stream(request):
    """
    ESP32音频流处理接口
    POST /api/esp32/audio-stream/
    支持多种音频格式：PCM, OPUS, WAV等
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    try:
        # 获取音频数据
        audio_data = request.body
        if not audio_data:
            return JsonResponse({'error': 'No audio data provided'}, status=400)

        # 获取音频格式参数
        format_type = request.GET.get('format', 'pcm').lower()
        sample_rate = int(request.GET.get('sample_rate', '16000'))
        channels = int(request.GET.get('channels', '1'))

        # 获取对话上下文ID（可选）
        conversation_id = request.GET.get('conversation_id')

        print(f"[ESP32音频流] 格式: {format_type}, 采样率: {sample_rate}, 通道: {channels}, 大小: {len(audio_data)} bytes")

        # 处理音频流
        if format_type == 'pcm':
            text = audio_service.process_pcm_stream(
                audio_data,
                sample_rate=sample_rate,
                channels=channels
            )
        elif format_type == 'opus':
            text = audio_service.process_opus_stream(audio_data, sample_rate=sample_rate)
        else:
            text = audio_service.process_audio_stream(
                audio_data,
                format_type=format_type,
                sample_rate=sample_rate,
                channels=channels
            )

        if not text:
            return JsonResponse({
                'success': False,
                'error': '语音识别失败，请重试'
            }, status=400)

        print(f"[语音转文字结果] {text}")

        # 返回识别结果
        response_data = {
            'success': True,
            'text': text,
            'conversation_id': conversation_id or str(uuid4())
        }

        return JsonResponse(response_data)

    except Exception as e:
        print(f"[ESP32音频流错误] {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'处理失败: {str(e)}'
        }, status=500)


@csrf_exempt
def esp32_ai_chat(request):
    """
    ESP32 AI对话接口
    POST /api/esp32/ai-chat/
    支持流式响应，通过WebSocket返回
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    try:
        # 解析请求数据
        data = json.loads(request.body)
        user_text = data.get('text', '').strip()
        conversation_id = data.get('conversation_id', str(uuid4()))

        if not user_text:
            return JsonResponse({'error': 'No text provided'}, status=400)

        print(f"[ESP32 AI对话] 对话ID: {conversation_id}, 用户输入: {user_text}")

        # 获取或创建对话上下文
        conversation = conversation_service.get_conversation(conversation_id)
        if not conversation:
            conversation = conversation_service.create_conversation(conversation_id)

        # 添加用户消息到上下文
        conversation_service.add_message(conversation_id, 'user', user_text)

        # 获取对话上下文用于AI
        context_messages = conversation_service.get_context_for_ai(conversation_id, 10)

        # 调用AI服务生成响应（这里可以传递上下文，但当前AI服务设计是单轮的）
        response_text = ai_service.generate_complete_response(user_text, "")

        # 添加AI响应到上下文
        conversation_service.add_message(conversation_id, 'assistant', response_text)

        return JsonResponse({
            'success': True,
            'response': response_text,
            'conversation_id': conversation_id
        })

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        print(f"[ESP32 AI对话错误] {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'AI对话失败: {str(e)}'
        }, status=500)


@csrf_exempt
def esp32_tcp_status(request):
    """
    获取ESP32 TCP服务器状态
    GET /api/esp32/tcp-status/
    """
    if request.method != 'GET':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    tcp_server_instance = get_tcp_server()
    status = {
        'running': tcp_server_instance.running,
        'host': tcp_server_instance.host,
        'port': tcp_server_instance.port,
        'connected_clients': len(tcp_server_instance.clients),
        'client_ids': list(tcp_server_instance.clients.keys())
    }

    return JsonResponse(status)


@csrf_exempt
def esp32_tcp_broadcast(request):
    """
    广播消息到所有连接的ESP32设备
    POST /api/esp32/tcp-broadcast/
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    try:
        data = json.loads(request.body)
        message = data.get('message', '')

        if not message:
            return JsonResponse({'error': 'No message provided'}, status=400)

        # 广播消息到所有TCP客户端
        tcp_server_instance = get_tcp_server()
        tcp_server_instance.broadcast_message({
            'type': 'broadcast',
            'message': message,
            'timestamp': time.time()
        })

        return JsonResponse({
            'success': True,
            'message': '广播成功',
            'client_count': len(tcp_server_instance.clients)
        })

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'广播失败: {str(e)}'
        }, status=500)
