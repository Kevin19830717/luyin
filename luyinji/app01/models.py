import os
import posixpath
import uuid
import wave
import contextlib
from django.db import models
from django.conf import settings
import filelock
from django.core.exceptions import ValidationError
from django.db import transaction
from django.contrib.auth.hashers import make_password, check_password



class User(models.Model):
    username = models.CharField(max_length=150, unique=True)
    password = models.CharField(max_length=128, blank=True, null=True)  # 首次登录为空
    created_at = models.DateTimeField(auto_now_add=True)
    last_login = models.DateTimeField(auto_now=True, null=True, blank=True)
    
    def set_password(self, raw_password):
        """设置密码"""
        self.password = make_password(raw_password)
    
    def check_password(self, raw_password):
        """验证密码"""
        if not self.password:
            return False
        return check_password(raw_password, self.password)
    
    @staticmethod
    def hash_password(raw_password):
        """静态方法：对密码进行哈希"""
        return make_password(raw_password)
    
    def __str__(self):
        return self.username
    
    class Meta:
        verbose_name = '用户'
        verbose_name_plural = '用户'


class RecordingManager(models.Manager):
    def get_available_id(self, user):
        """获取用户的最小可用ID（线程安全版）"""
        lock_path = os.path.join(settings.MEDIA_ROOT, f'id_lock_{user.id}.lock')
        with filelock.FileLock(lock_path):
            used_ids = set(self.filter(user=user).values_list('id_int', flat=True))
            if not used_ids:
                return 1
            max_id = max(used_ids)
            for i in range(1, max_id + 1):
                if i not in used_ids:
                    return i
            return max_id + 1


class Recording(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='recordings', null=True, blank=True)
    id_int = models.IntegerField(editable=False, default=0)
    name = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500)  # 存储如 'recordings/user_1/新录音01.wav'
    duration = models.CharField(max_length=20, default="00:00")
    created_at = models.DateTimeField(auto_now_add=True)

    objects = RecordingManager()

    class Meta:
        ordering = ['id_int']
        verbose_name = '录音文件'
        verbose_name_plural = '录音文件'
        unique_together = ['user', 'id_int']  # 用户内ID唯一

    def clean(self):
        """验证文件路径格式"""
        # 只验证路径是否包含用户目录，不再验证具体文件名格式
        expected_dir = f'recordings/user_{self.user.id}/'
        if not self.file_path.startswith('recordings/'):
            raise ValidationError(f"文件路径必须位于用户目录下")

    @property
    def file_url(self):
        """前端可直接访问的URL"""
        return f"{settings.MEDIA_URL}{self.file_path}"

    @property
    def physical_path(self):
        """物理文件绝对路径"""
        return os.path.join(settings.MEDIA_ROOT, self.file_path)

    @classmethod
    def calculate_duration(cls, filepath):
        """计算音频时长"""
        try:
            with contextlib.closing(wave.open(filepath, 'r')) as f:
                frames = f.getnframes()
                rate = f.getframerate()
                seconds = frames / float(rate)
                return f"{int(seconds // 60):02d}:{int(seconds % 60):02d}"
        except:
            return "00:00"

    @classmethod
    def create_from_file(cls, filepath, user, filename):
        """
        从物理文件创建记录（使用客户端提供的原始文件名）
        返回: (recording_obj, created)
        """
        if not filename:
            raise ValueError("必须提供文件名")
            
        lock_path = filepath + '.lock'
        with filelock.FileLock(lock_path):
            # 检查文件有效性
            if not os.path.exists(filepath):
                raise FileNotFoundError(f"文件不存在: {filepath}")
            
            # 使用客户端提供的原始文件名
            new_filename = filename
            recording_name = os.path.splitext(filename)[0]  # 去掉扩展名作为录音名称
            new_id = cls.objects.get_available_id(user)
            
            user_dir = f'recordings/user_{user.id}'
            relative_path = posixpath.join(user_dir, new_filename)
            absolute_path = os.path.join(settings.MEDIA_ROOT, relative_path)
            
            # 确保用户目录存在
            os.makedirs(os.path.dirname(absolute_path), exist_ok=True)

            # 如果目标文件已存在，添加数字后缀
            counter = 1
            original_recording_name = recording_name
            
            while os.path.exists(absolute_path):
                name_without_ext = os.path.splitext(new_filename)[0]
                ext = os.path.splitext(new_filename)[1]
                new_filename_with_counter = f"{name_without_ext}_{counter}{ext}"
                relative_path = posixpath.join(user_dir, new_filename_with_counter)
                absolute_path = os.path.join(settings.MEDIA_ROOT, relative_path)
                recording_name = f"{original_recording_name}_{counter}"
                counter += 1

            # 重命名文件
            os.rename(filepath, absolute_path)

            # 使用事务确保数据库写入后再返回
            with transaction.atomic():
                recording, created = cls.objects.get_or_create(
                    user=user,
                    id_int=new_id,
                    defaults={
                        'name': recording_name,
                        'file_path': relative_path,
                        'duration': cls.calculate_duration(absolute_path)
                    }
                )
            return recording, created

    def delete(self, *args, **kwargs):
        """删除时同时删除物理文件"""
        if os.path.exists(self.physical_path):
            os.remove(self.physical_path)
        super().delete(*args, **kwargs)


class SpeechToText(models.Model):
    """语音转文字结果存储（每个录音只保存一条记录）"""
    recording = models.OneToOneField(Recording, on_delete=models.CASCADE, related_name='speech_text')
    text_content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = '语音转文字结果'
        verbose_name_plural = '语音转文字结果'


class AIChatHistory(models.Model):
    """AI对话历史记录（可存储多条）"""
    recording = models.ForeignKey(Recording, on_delete=models.CASCADE, related_name='ai_chats')
    user_message = models.TextField()
    ai_response = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'AI对话历史'
        verbose_name_plural = 'AI对话历史'
        ordering = ['created_at']


class RecordingMemo(models.Model):
    """录音备忘录（每个录音只保存一条记录）"""
    recording = models.OneToOneField(Recording, on_delete=models.CASCADE, related_name='memo')
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = '录音备忘录'
        verbose_name_plural = '录音备忘录'