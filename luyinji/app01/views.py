from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import Recording
from .services.audio_service import AudioService
from .services.ai_service import AIService
import json
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

audio_service = AudioService()
ai_service = AIService()

from django.core.exceptions import ValidationError
import os


@csrf_exempt
def delete_recording(request, recording_id):
    try:
        recording = Recording.objects.get(id=recording_id)

        # 物理删除文件（可选）
        if os.path.exists(recording.get_absolute_path()):
            os.remove(recording.get_absolute_path())

        recording.delete()

        # 通知前端删除事件
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            "recordings",
            {
                "type": "recording.delete",
                "data": {'id': str(recording.id)}
            }
        )

        return JsonResponse({'status': 'success'})
    except Recording.DoesNotExist:
        return JsonResponse({'error': 'Recording not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def rename_recording(request, recording_id):
    try:
        data = json.loads(request.body)
        new_name = data.get('new_name')

        if not new_name or len(new_name) > 255:
            raise ValidationError("Invalid name")

        recording = Recording.objects.get(id=recording_id)
        recording.name = new_name
        recording.save()

        # 通知前端更新事件
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            "recordings",
            {
                "type": "recording.update",
                "data": {
                    'id': str(recording.id),
                    'name': recording.name,
                    'duration': recording.duration,
                    'filePath': recording.file_path
                }
            }
        )

        return JsonResponse({'status': 'success'})
    except Recording.DoesNotExist:
        return JsonResponse({'error': 'Recording not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


def notify_frontend(recording_id):
    """通知前端有新录音"""
    channel_layer = get_channel_layer()
    recording = Recording.objects.get(id=recording_id)
    async_to_sync(channel_layer.group_send)(
        "recordings",
        {
            "type": "recording.update",
            "data": {
                'id': str(recording.id),
                'name': recording.name,
                'duration': recording.duration,
                'filePath': recording.file_path
            }
        }
    )

@csrf_exempt
def init_recording(request):
    if not Recording.objects.exists():
        recording = Recording.objects.create()
        notify_frontend(recording.id)
    return JsonResponse({'status': 'success'})

@csrf_exempt
def recording_list(request):
    recordings = Recording.objects.all().values('id', 'name', 'duration', 'file_path')
    return JsonResponse({'recordings': list(recordings)})


@csrf_exempt
def convert_audio(request, recording_id):
    recording = Recording.objects.get(id=recording_id)
    try:
        text = audio_service.convert_to_text(recording.get_absolute_path())
        return JsonResponse({'text': text})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


@csrf_exempt
def ai_process(request, recording_id):
    try:
        data = json.loads(request.body)
        recording = Recording.objects.get(id=recording_id)

        txta = audio_service.convert_to_text(recording.get_absolute_path())
        txtb = data.get('user_input', '')

        response = ai_service.generate_response(txta, txtb)
        return JsonResponse({'response': response})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)