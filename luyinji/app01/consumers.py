import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .models import Recording
from .services.audio_service import AudioService
from .services.ai_service import AIService
from .services.conversation_service import conversation_service
from .services.esp32_service import esp32_connection_manager, esp32_error_handler


class RecordingConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.channel_layer.group_add("recordings", self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard("recordings", self.channel_name)

    async def notification(self, event):
        """仅推送事件类型"""
        await self.send(text_data=json.dumps({
            'type': 'file_changed',
            'event': event['event']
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


class ESP32Consumer(AsyncWebsocketConsumer):
    """ESP32专用WebSocket消费者"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.audio_service = AudioService()
        self.ai_service = AIService()
        self.conversation_service = conversation_service
        self.conversation_id = None
        self.device_info = None

    async def connect(self):
        """建立连接"""
        await self.channel_layer.group_add("esp32_devices", self.channel_name)
        await self.accept()
        print(f"[ESP32 WebSocket] 设备连接: {self.channel_name}")

        # 初始化连接状态
        self.device_id = None
        self.device_info = None
        self.connection_established = True

    async def disconnect(self, close_code):
        """断开连接"""
        try:
            # 处理设备断开
            if hasattr(self, 'device_id') and self.device_id:
                await esp32_connection_manager.handle_disconnect(self.device_id, self.channel_name)

            await self.channel_layer.group_discard("esp32_devices", self.channel_name)
            print(f"[ESP32 WebSocket] 设备断开: {self.channel_name}, 代码: {close_code}")

        except Exception as e:
            print(f"[ESP32断开连接错误] {str(e)}")
        finally:
            self.connection_established = False

    async def receive(self, text_data):
        """接收消息"""
        try:
            data = json.loads(text_data)
            message_type = data.get('type', '')

            if message_type == 'register_device':
                # 设备注册
                await self.handle_device_registration(data)
            elif message_type == 'audio_data':
                # 处理音频数据
                await self.handle_audio_data(data)
            elif message_type == 'chat_request':
                # 处理聊天请求
                await self.handle_chat_request(data)
            elif message_type == 'heartbeat':
                # 心跳包
                if hasattr(self, 'device_id') and self.device_id:
                    await esp32_connection_manager.update_heartbeat(self.device_id)

                await self.send(text_data=json.dumps({
                    'type': 'heartbeat_ack',
                    'timestamp': 'connected',
                    'device_id': getattr(self, 'device_id', None)
                }))
            else:
                await self.send(text_data=json.dumps({
                    'type': 'error',
                    'message': f'未知消息类型: {message_type}'
                }))

        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': '无效的JSON数据'
            }))
        except Exception as e:
            print(f"[ESP32 WebSocket错误] {str(e)}")

            # 记录错误
            error_result = esp32_error_handler.handle_error(
                getattr(self, 'device_id', 'unknown'),
                'websocket_error',
                str(e)
            )

            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': str(e),
                'should_throttle': error_result.get('should_throttle', False)
            }))

    async def handle_audio_data(self, data):
        """处理音频数据"""
        try:
            audio_data = data.get('audio_data')
            format_type = data.get('format', 'pcm')
            sample_rate = data.get('sample_rate', 16000)
            channels = data.get('channels', 1)
            conversation_id = data.get('conversation_id')

            if not audio_data:
                await self.send(text_data=json.dumps({
                    'type': 'error',
                    'message': '没有音频数据'
                }))
                return

            # 异步处理音频（避免阻塞WebSocket）
            import base64
            if isinstance(audio_data, str):
                # 如果是base64编码的字符串，解码为bytes
                audio_bytes = base64.b64decode(audio_data)
            else:
                audio_bytes = bytes(audio_data)

            # 在后台线程中处理音频
            from asgiref.sync import sync_to_async
            text = await sync_to_async(self._process_audio_background)(
                audio_bytes, format_type, sample_rate, channels
            )

            if text:
                # 如果有对话ID，将语音识别结果添加到对话上下文
                if conversation_id:
                    self.conversation_service.add_message(
                        conversation_id,
                        'user',
                        f"[语音输入] {text}",
                        {'source': 'speech_recognition', 'device': self.device_id}
                    )

                await self.send(text_data=json.dumps({
                    'type': 'speech_recognition',
                    'text': text,
                    'conversation_id': conversation_id,
                    'device_id': getattr(self, 'device_id', None)
                }))
            else:
                await self.send(text_data=json.dumps({
                    'type': 'error',
                    'message': '语音识别失败'
                }))

        except Exception as e:
            print(f"[音频数据处理错误] {str(e)}")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': f'音频处理失败: {str(e)}'
            }))

    def _process_audio_background(self, audio_bytes, format_type, sample_rate, channels):
        """后台处理音频数据"""
        try:
            return self.audio_service.process_audio_stream(
                audio_bytes,
                format_type=format_type,
                sample_rate=sample_rate,
                channels=channels
            )
        except Exception as e:
            print(f"[后台音频处理错误] {str(e)}")
            return ""

    async def handle_chat_request(self, data):
        """处理聊天请求"""
        try:
            user_text = data.get('text', '').strip()
            conversation_id = data.get('conversation_id')

            if not user_text:
                await self.send(text_data=json.dumps({
                    'type': 'error',
                    'message': '没有文本内容'
                }))
                return

            # 获取或创建对话上下文
            if conversation_id:
                conversation = self.conversation_service.get_conversation(conversation_id)
                if not conversation:
                    conversation = self.conversation_service.create_conversation(conversation_id)
            else:
                conversation = self.conversation_service.create_conversation()
                conversation_id = conversation['id']

            # 设置设备信息
            if self.device_info:
                self.conversation_service.update_device_info(conversation_id, self.device_info)

            # 添加用户消息到上下文
            self.conversation_service.add_message(conversation_id, 'user', user_text)

            # 流式发送AI响应
            from asgiref.sync import sync_to_async
            stream_response = await sync_to_async(self.ai_service.generate_chat_stream_response)(user_text)

            # 发送开始信号
            await self.send(text_data=json.dumps({
                'type': 'chat_start',
                'conversation_id': conversation_id
            }))

            full_response = ""
            for chunk in stream_response:
                content = chunk.choices[0].delta.content or ""
                if content:
                    full_response += content
                    await self.send(text_data=json.dumps({
                        'type': 'chat_content',
                        'content': content,
                        'conversation_id': conversation_id
                    }))

                if chunk.choices[0].finish_reason == 'stop':
                    # 添加AI响应到上下文
                    self.conversation_service.add_message(conversation_id, 'assistant', full_response)

                    await self.send(text_data=json.dumps({
                        'type': 'chat_end',
                        'conversation_id': conversation_id,
                        'full_response': full_response
                    }))
                    break

        except Exception as e:
            print(f"[聊天请求处理错误] {str(e)}")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': f'聊天处理失败: {str(e)}'
            }))

    # 广播消息到所有ESP32设备
    async def esp32_broadcast(self, event):
        """广播消息到所有连接的ESP32设备"""
        await self.send(text_data=json.dumps(event['data']))

    async def handle_device_registration(self, data):
        """处理设备注册"""
        try:
            device_id = data.get('device_id')
            device_info = data.get('device_info', {})

            if not device_id:
                device_id = f"esp32_{self.channel_name}"

            self.device_id = device_id
            self.device_info = {
                'device_id': device_id,
                'ip_address': data.get('ip_address'),
                'firmware_version': data.get('firmware_version'),
                'connected_at': 'now',
                **device_info
            }

            # 使用连接管理器注册设备
            success = await esp32_connection_manager.register_device(
                device_id, self.channel_name, self.device_info
            )

            if success:
                await self.send(text_data=json.dumps({
                    'type': 'registration_success',
                    'device_id': device_id,
                    'server_time': 'connected',
                    'heartbeat_interval': esp32_connection_manager.heartbeat_interval
                }))

                print(f"[ESP32设备注册] ID: {device_id}, 信息: {self.device_info}")
            else:
                await self.send(text_data=json.dumps({
                    'type': 'registration_failed',
                    'error': '注册失败，请重试'
                }))

        except Exception as e:
            print(f"[设备注册错误] {str(e)}")

            # 记录错误
            error_result = esp32_error_handler.handle_error(
                getattr(self, 'device_id', 'unknown'),
                'registration_error',
                str(e)
            )

            await self.send(text_data=json.dumps({
                'type': 'registration_failed',
                'error': str(e),
                'should_throttle': error_result.get('should_throttle', False)
            }))
