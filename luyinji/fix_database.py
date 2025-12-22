#!/usr/bin/env python
import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'luyinji.settings')
django.setup()

from app01.models import User, Recording
from django.db import transaction

def fix_database():
    try:
        with transaction.atomic():
            # 创建默认用户
            default_user, created = User.objects.get_or_create(
                username='default_user',
                defaults={'password': 'default_password'}
            )
            
            if created:
                default_user.set_password('default_password')
                default_user.save()
                print(f"创建默认用户: {default_user.username}")
            else:
                print(f"默认用户已存在: {default_user.username}")
            
            # 更新所有没有用户关联的录音记录
            recordings_without_user = Recording.objects.filter(user__isnull=True)
            count = recordings_without_user.count()
            
            if count > 0:
                recordings_without_user.update(user=default_user)
                print(f"更新了 {count} 条录音记录，关联到默认用户")
            else:
                print("所有录音记录都已有用户关联")
                
            print("数据库修复完成！")
            
    except Exception as e:
        print(f"修复过程中出现错误: {e}")
        return False
    
    return True

if __name__ == '__main__':
    success = fix_database()
    sys.exit(0 if success else 1)