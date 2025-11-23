import asyncio
import json
import logging
from datetime import datetime, timedelta
from django.core.cache import cache
from channels.layers import get_channel_layer

logger = logging.getLogger(__name__)


class ESP32ConnectionManager:
    """ESP32连接管理器"""

    def __init__(self):
        self.channel_layer = get_channel_layer()
        self.connection_timeout = 30  # 连接超时时间（秒）
        self.heartbeat_interval = 25  # 心跳间隔（秒）
        self.max_reconnect_attempts = 5  # 最大重连次数
        self.reconnect_delay = 2  # 重连延迟（秒）

    async def register_device(self, device_id, channel_name, device_info=None):
        """注册ESP32设备"""
        try:
            device_data = {
                'device_id': device_id,
                'channel_name': channel_name,
                'device_info': device_info or {},
                'connected_at': datetime.now().isoformat(),
                'last_heartbeat': datetime.now().isoformat(),
                'status': 'connected',
                'reconnect_count': 0
            }

            cache_key = f"esp32_device:{device_id}"
            cache.set(cache_key, device_data, timeout=3600)  # 1小时超时

            # 广播设备上线消息
            await self.channel_layer.group_send(
                "esp32_devices",
                {
                    'type': 'esp32_broadcast',
                    'data': {
                        'type': 'device_online',
                        'device_id': device_id,
                        'device_info': device_info
                    }
                }
            )

            logger.info(f"ESP32设备注册成功: {device_id}")
            return True

        except Exception as e:
            logger.error(f"ESP32设备注册失败: {device_id}, 错误: {str(e)}")
            return False

    async def update_heartbeat(self, device_id):
        """更新设备心跳"""
        try:
            cache_key = f"esp32_device:{device_id}"
            device_data = cache.get(cache_key)

            if device_data:
                device_data['last_heartbeat'] = datetime.now().isoformat()
                device_data['status'] = 'connected'
                cache.set(cache_key, device_data, timeout=3600)
                return True
            else:
                logger.warning(f"设备心跳更新失败，未找到设备: {device_id}")
                return False

        except Exception as e:
            logger.error(f"设备心跳更新错误: {device_id}, 错误: {str(e)}")
            return False

    async def handle_disconnect(self, device_id, channel_name):
        """处理设备断开连接"""
        try:
            cache_key = f"esp32_device:{device_id}"
            device_data = cache.get(cache_key)

            if device_data:
                device_data['status'] = 'disconnected'
                device_data['disconnected_at'] = datetime.now().isoformat()
                device_data['reconnect_count'] += 1
                cache.set(cache_key, device_data, timeout=300)  # 5分钟后过期

                # 广播设备离线消息
                await self.channel_layer.group_send(
                    "esp32_devices",
                    {
                        'type': 'esp32_broadcast',
                        'data': {
                            'type': 'device_offline',
                            'device_id': device_id,
                            'reconnect_count': device_data['reconnect_count']
                        }
                    }
                )

                logger.info(f"ESP32设备断开连接: {device_id}")

                # 如果重连次数过多，标记为需要手动重连
                if device_data['reconnect_count'] >= self.max_reconnect_attempts:
                    await self._mark_device_needs_reconnect(device_id)

            return True

        except Exception as e:
            logger.error(f"处理设备断开错误: {device_id}, 错误: {str(e)}")
            return False

    async def _mark_device_needs_reconnect(self, device_id):
        """标记设备需要手动重连"""
        try:
            cache_key = f"esp32_device:{device_id}"
            device_data = cache.get(cache_key)

            if device_data:
                device_data['status'] = 'needs_reconnect'
                device_data['needs_reconnect_at'] = datetime.now().isoformat()
                cache.set(cache_key, device_data, timeout=3600)

                logger.warning(f"设备标记为需要手动重连: {device_id}")

        except Exception as e:
            logger.error(f"标记设备重连状态错误: {device_id}, 错误: {str(e)}")

    def get_device_status(self, device_id):
        """获取设备状态"""
        try:
            cache_key = f"esp32_device:{device_id}"
            device_data = cache.get(cache_key)

            if device_data:
                # 检查是否超时
                last_heartbeat = datetime.fromisoformat(device_data.get('last_heartbeat', ''))
                if datetime.now() - last_heartbeat > timedelta(seconds=self.connection_timeout):
                    device_data['status'] = 'timeout'
                    cache.set(cache_key, device_data, timeout=300)

                return device_data
            else:
                return None

        except Exception as e:
            logger.error(f"获取设备状态错误: {device_id}, 错误: {str(e)}")
            return None

    def get_all_devices(self):
        """获取所有设备状态"""
        try:
            # 注意：Django缓存没有通配符查询，这里需要遍历或使用其他存储方式
            # 暂时返回空列表，实际使用时需要实现更复杂的逻辑
            devices = []
            # 这里应该实现获取所有ESP32设备的逻辑
            return devices

        except Exception as e:
            logger.error(f"获取所有设备错误: {str(e)}")
            return []

    async def send_command_to_device(self, device_id, command, data=None):
        """向指定设备发送命令"""
        try:
            device_data = self.get_device_status(device_id)
            if not device_data or device_data['status'] != 'connected':
                return False

            channel_name = device_data.get('channel_name')
            if not channel_name:
                return False

            # 发送命令到设备
            await self.channel_layer.send(
                channel_name,
                {
                    'type': 'esp32_command',
                    'command': command,
                    'data': data or {}
                }
            )

            return True

        except Exception as e:
            logger.error(f"发送命令到设备错误: {device_id}, 错误: {str(e)}")
            return False

    async def broadcast_command(self, command, data=None, exclude_device=None):
        """广播命令到所有设备"""
        try:
            await self.channel_layer.group_send(
                "esp32_devices",
                {
                    'type': 'esp32_broadcast',
                    'data': {
                        'type': 'command',
                        'command': command,
                        'data': data or {},
                        'exclude_device': exclude_device
                    }
                }
            )
            return True

        except Exception as e:
            logger.error(f"广播命令错误: {str(e)}")
            return False


class ESP32ErrorHandler:
    """ESP32错误处理和恢复"""

    def __init__(self):
        self.error_counts = {}  # 设备错误计数
        self.max_errors_per_hour = 10  # 每小时最大错误数
        self.error_reset_interval = 3600  # 错误计数重置间隔（秒）

    def handle_error(self, device_id, error_type, error_message):
        """处理设备错误"""
        try:
            current_time = datetime.now().timestamp()

            if device_id not in self.error_counts:
                self.error_counts[device_id] = {
                    'count': 0,
                    'last_reset': current_time,
                    'errors': []
                }

            device_errors = self.error_counts[device_id]

            # 检查是否需要重置计数
            if current_time - device_errors['last_reset'] > self.error_reset_interval:
                device_errors['count'] = 0
                device_errors['last_reset'] = current_time
                device_errors['errors'] = []

            # 记录错误
            device_errors['count'] += 1
            device_errors['errors'].append({
                'type': error_type,
                'message': error_message,
                'timestamp': current_time
            })

            # 限制错误历史长度
            if len(device_errors['errors']) > 50:
                device_errors['errors'] = device_errors['errors'][-50:]

            logger.warning(f"设备错误记录: {device_id}, 类型: {error_type}, 计数: {device_errors['count']}")

            # 如果错误次数过多，返回需要限制的信号
            if device_errors['count'] >= self.max_errors_per_hour:
                return {
                    'should_throttle': True,
                    'throttle_duration': 300,  # 5分钟限制
                    'error_count': device_errors['count']
                }

            return {
                'should_throttle': False,
                'error_count': device_errors['count']
            }

        except Exception as e:
            logger.error(f"错误处理失败: {device_id}, 错误: {str(e)}")
            return {'should_throttle': False, 'error_count': 0}

    def get_error_stats(self, device_id):
        """获取设备错误统计"""
        try:
            if device_id in self.error_counts:
                return self.error_counts[device_id]
            else:
                return {'count': 0, 'errors': []}
        except Exception as e:
            logger.error(f"获取错误统计失败: {device_id}, 错误: {str(e)}")
            return {'count': 0, 'errors': []}

    def reset_error_count(self, device_id):
        """重置设备错误计数"""
        try:
            if device_id in self.error_counts:
                self.error_counts[device_id]['count'] = 0
                self.error_counts[device_id]['errors'] = []
                logger.info(f"重置设备错误计数: {device_id}")
        except Exception as e:
            logger.error(f"重置错误计数失败: {device_id}, 错误: {str(e)}")


# 全局实例
esp32_connection_manager = ESP32ConnectionManager()
esp32_error_handler = ESP32ErrorHandler()
