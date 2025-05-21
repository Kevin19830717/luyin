import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .models import Recording


class RecordingConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.channel_layer.group_add("recordings", self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard("recordings", self.channel_name)

    async def recording_update(self, event):
        """推送录音更新事件"""
        await self.send(text_data=json.dumps({
            'type': 'recording.update',
            'data': event['data']
        }))

    async def recording_delete(self, event):
        """处理删除事件"""
        await self.send(text_data=json.dumps({
            'type': 'recording.delete',
            'data': event['data']
        }))

    @database_sync_to_async
    def get_recording_data(self, recording_id):
        """同步查询录音数据"""
        recording = Recording.objects.get(id=recording_id)
        return {
            'id': str(recording.id),
            'name': recording.name,
            'duration': recording.duration,
            'filePath': recording.file_path
        }
