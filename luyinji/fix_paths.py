#!/usr/bin/env python
import os
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'luyinji.settings')
django.setup()

from app01.models import Recording

def fix_recording_paths():
    """修复录音文件路径中的反斜杠问题"""
    print("开始修复录音文件路径...")
    
    # 获取所有包含反斜杠的记录
    recordings_to_fix = Recording.objects.filter(file_path__contains='\\')
    
    print(f"找到 {recordings_to_fix.count()} 条需要修复的记录")
    
    fixed_count = 0
    for recording in recordings_to_fix:
        old_path = recording.file_path
        # 将反斜杠替换为正斜杠
        new_path = old_path.replace('\\', '/')
        
        if old_path != new_path:
            recording.file_path = new_path
            recording.save()
            print(f"修复记录 ID {recording.id_int}: {old_path} -> {new_path}")
            fixed_count += 1
    
    print(f"修复完成！共修复了 {fixed_count} 条记录")
    
    # 验证修复结果
    print("\n验证修复结果:")
    sample_recordings = Recording.objects.all()[:5]
    for recording in sample_recordings:
        print(f"ID: {recording.id_int}, Path: {recording.file_path}")

if __name__ == '__main__':
    fix_recording_paths()