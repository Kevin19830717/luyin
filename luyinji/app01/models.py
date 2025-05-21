from django.db import models

# Create your models here.
from django.db import models
import uuid
import os

class Recording(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, default="录音文件")
    file_path = models.CharField(max_length=500, default=r"C:\Users\Kevin\Desktop\srkl.wav")
    duration = models.CharField(max_length=20, default="00:30")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def get_absolute_path(self):
        return self.file_path