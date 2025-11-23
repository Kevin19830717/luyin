#!/usr/bin/env python3
"""
测试重复启动TCP服务器问题
"""

import sys
import os

# 添加项目路径
project_root = os.path.dirname(os.path.abspath(__file__))
luyinji_path = os.path.join(project_root, 'luyinji')
sys.path.insert(0, project_root)
sys.path.insert(0, luyinji_path)

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'luyinji.settings')

try:
    import django
    django.setup()
    from app01.tcp_server import get_tcp_server
    print("Django setup successful")
except Exception as e:
    print(f"Setup failed: {e}")
    sys.exit(1)

def test_duplicate_start():
    """测试重复启动TCP服务器"""
    print("=" * 60)
    print("测试TCP服务器重复启动问题")
    print("=" * 60)

    # 第一次获取服务器
    print("\n1. 第一次获取TCP服务器实例...")
    server1 = get_tcp_server(host='127.0.0.1', port=8888)
    print(f"服务器1: {server1}")

    # 启动服务器
    print("\n2. 启动TCP服务器...")
    try:
        server1.start()
        print("服务器启动成功")
    except Exception as e:
        print(f"服务器启动失败: {e}")

    # 第二次获取服务器（应该返回同一个实例）
    print("\n3. 第二次获取TCP服务器实例...")
    server2 = get_tcp_server(host='127.0.0.1', port=8888)
    print(f"服务器2: {server2}")
    print(f"是否是同一个实例: {server1 is server2}")

    # 尝试再次启动（应该被阻止）
    print("\n4. 尝试再次启动TCP服务器...")
    try:
        server2.start()
        print("第二次启动成功")
    except Exception as e:
        print(f"第二次启动失败: {e}")

    # 清理
    print("\n5. 停止TCP服务器...")
    server1.stop()

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)

if __name__ == "__main__":
    test_duplicate_start()
