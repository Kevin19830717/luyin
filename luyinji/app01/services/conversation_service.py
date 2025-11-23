import json
import uuid
from datetime import datetime, timedelta
from django.core.cache import cache
from django.conf import settings


class ConversationService:
    """智能对话上下文管理服务"""

    def __init__(self):
        self.cache_timeout = 3600  # 1小时缓存超时
        self.max_context_length = 20  # 最大上下文长度（轮对话）
        self.max_conversation_age = timedelta(hours=24)  # 对话最大存活时间

    def get_conversation(self, conversation_id):
        """获取对话上下文"""
        if not conversation_id:
            return None

        cache_key = f"conversation:{conversation_id}"
        conversation_data = cache.get(cache_key)

        if conversation_data:
            # 检查对话是否过期
            created_at = datetime.fromisoformat(conversation_data.get('created_at', ''))
            if datetime.now() - created_at > self.max_conversation_age:
                # 对话过期，删除并返回None
                cache.delete(cache_key)
                return None

            return conversation_data

        return None

    def create_conversation(self, conversation_id=None):
        """创建新对话"""
        if not conversation_id:
            conversation_id = str(uuid.uuid4())

        conversation_data = {
            'id': conversation_id,
            'created_at': datetime.now().isoformat(),
            'updated_at': datetime.now().isoformat(),
            'messages': [],
            'metadata': {
                'total_messages': 0,
                'esp32_device': None,
                'language': 'zh-CN'
            }
        }

        cache_key = f"conversation:{conversation_id}"
        cache.set(cache_key, conversation_data, self.cache_timeout)

        return conversation_data

    def add_message(self, conversation_id, role, content, metadata=None):
        """添加消息到对话上下文"""
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            conversation = self.create_conversation(conversation_id)

        # 创建消息对象
        message = {
            'role': role,  # 'user', 'assistant', 'system'
            'content': content,
            'timestamp': datetime.now().isoformat(),
            'metadata': metadata or {}
        }

        # 添加到消息列表
        conversation['messages'].append(message)
        conversation['metadata']['total_messages'] += 1
        conversation['updated_at'] = datetime.now().isoformat()

        # 限制上下文长度（保留最新的消息）
        if len(conversation['messages']) > self.max_context_length:
            conversation['messages'] = conversation['messages'][-self.max_context_length:]

        # 更新缓存
        cache_key = f"conversation:{conversation_id}"
        cache.set(cache_key, conversation, self.cache_timeout)

        return conversation

    def get_recent_messages(self, conversation_id, limit=10):
        """获取最近的消息"""
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            return []

        messages = conversation.get('messages', [])
        return messages[-limit:] if limit else messages

    def clear_conversation(self, conversation_id):
        """清除对话上下文"""
        cache_key = f"conversation:{conversation_id}"
        cache.delete(cache_key)
        return True

    def update_device_info(self, conversation_id, device_info):
        """更新设备信息"""
        conversation = self.get_conversation(conversation_id)
        if conversation:
            conversation['metadata']['esp32_device'] = device_info
            conversation['updated_at'] = datetime.now().isoformat()

            cache_key = f"conversation:{conversation_id}"
            cache.set(cache_key, conversation, self.cache_timeout)

            return True
        return False

    def get_conversation_stats(self, conversation_id):
        """获取对话统计信息"""
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            return None

        messages = conversation.get('messages', [])
        user_messages = [m for m in messages if m['role'] == 'user']
        assistant_messages = [m for m in messages if m['role'] == 'assistant']

        return {
            'conversation_id': conversation_id,
            'created_at': conversation.get('created_at'),
            'updated_at': conversation.get('updated_at'),
            'total_messages': len(messages),
            'user_messages': len(user_messages),
            'assistant_messages': len(assistant_messages),
            'device_info': conversation.get('metadata', {}).get('esp32_device')
        }

    def cleanup_expired_conversations(self):
        """清理过期的对话（可作为定时任务调用）"""
        # 注意：Django缓存没有直接的清理过期对话的方法
        # 这里只是一个接口，实际清理需要依赖缓存后端的配置
        pass

    def get_context_for_ai(self, conversation_id, max_messages=10):
        """获取适合AI处理的上下文"""
        messages = self.get_recent_messages(conversation_id, max_messages)

        # 转换为AI API期望的格式
        context = []
        for msg in messages:
            context.append({
                'role': msg['role'],
                'content': msg['content']
            })

        return context

    def save_conversation_to_db(self, conversation_id):
        """将对话保存到数据库（可选，用于持久化重要对话）"""
        # 这里可以实现将对话保存到数据库的逻辑
        # 目前暂时不需要，因为ESP32对话通常是临时的
        pass


# 全局对话服务实例
conversation_service = ConversationService()
