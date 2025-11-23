#!/usr/bin/env python3
"""
测试runserver_with_tcp的锁文件逻辑
"""

import os
import tempfile

# 复制runserver_with_tcp中的逻辑
tcp_server_lock_file = os.path.join(tempfile.gettempdir(), 'django_tcp_server.lock')

print(f"锁文件路径: {tcp_server_lock_file}")

# 检查TCP服务器是否已经启动（复制runserver_with_tcp的逻辑）
tcp_server_started = os.path.exists(tcp_server_lock_file)

if not tcp_server_started:
    print("锁文件不存在，创建锁文件并启动TCP服务器")
    # 创建锁文件
    try:
        with open(tcp_server_lock_file, 'w') as f:
            f.write(f"{os.getpid()}\n127.0.0.1:8888")
        print("锁文件创建成功")
        print("TCP服务器启动逻辑...")
    except Exception as e:
        print(f"创建锁文件失败: {e}")
else:
    print("锁文件存在，读取内容:")
    try:
        with open(tcp_server_lock_file, 'r') as f:
            content = f.read().strip()
            print(f"锁文件内容: {content}")
            print("TCP服务器已在运行，跳过启动")
    except Exception as e:
        print(f"读取锁文件失败: {e}")

print(f"当前进程ID: {os.getpid()}")
