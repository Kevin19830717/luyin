import os
import time

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import django
from django.conf import settings
import filelock
from datetime import datetime


class RecordingEventHandler(FileSystemEventHandler):
    def __init__(self):
        self.processing = set()
        self.global_lock = filelock.FileLock(
            os.path.join(settings.MEDIA_ROOT, 'global_watcher.lock')
        )

    def on_created(self, event):
        if event.is_directory or not event.src_path.endswith('.wav'):
            return

        with self.global_lock:
            if event.src_path in self.processing:
                return

            self.processing.add(event.src_path)
            try:
                from app01.models import Recording
                recording, created = Recording.create_from_file(event.src_path)
                if created:
                    print(f"[{datetime.now()}] 已添加: {recording.file_path}")

                    # 确保仅在数据库写入完成后发送通知
                    channel_layer = get_channel_layer()
                    async_to_sync(channel_layer.group_send)(
                        "recordings",
                        {"type": "notification", "event": "file_changed"}
                    )
            except Exception as e:
                print(f"[{datetime.now()}] 处理失败 {os.path.basename(event.src_path)}: {str(e)}")
            finally:
                self.processing.remove(event.src_path)


def initialize_watcher():
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'luyinji.settings')
    django.setup()

    # 确保目录存在
    media_dir = os.path.join(settings.MEDIA_ROOT, 'recordings')
    os.makedirs(media_dir, exist_ok=True)

    # 初始化文件监听
    observer = Observer()
    event_handler = RecordingEventHandler()
    observer.schedule(event_handler, media_dir, recursive=False)

    print(f"[{datetime.now()}] 启动文件监听服务，监控目录: {media_dir}")
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()