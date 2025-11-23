#!/usr/bin/env python3
"""
测试TCP服务器的独立脚本
"""

import sys
import os
import time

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
    print("Django setup successful")
except Exception as e:
    print(f"Django setup failed: {e}")
    sys.exit(1)

try:
    from app01.tcp_server import get_tcp_server
    print("TCP server import successful")
except Exception as e:
    print(f"TCP server import failed: {e}")
    sys.exit(1)

def test_tcp_server():
    """测试TCP服务器"""
    print("=== 测试TCP服务器 ===")

    try:
        # 获取TCP服务器实例
        print("正在获取TCP服务器实例...")
        tcp_server = get_tcp_server()
        tcp_server.host = '127.0.0.1'
        tcp_server.port = 8888
        print(f"TCP服务器配置: {tcp_server.host}:{tcp_server.port}")

        # 启动TCP服务器
        print("正在启动TCP服务器...")
        tcp_server.start()
        print(f"TCP服务器启动成功: {tcp_server.host}:{tcp_server.port}")

        # 等待用户输入测试
        print("\nTCP服务器正在运行...")
        print("您可以:")
        print("1. 在浏览器中访问: http://127.0.0.1:8000/chat/")
        print("2. 使用测试脚本测试TCP连接")
        print("3. 按Ctrl+C停止服务器")

        # 保持运行
        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print("\n正在停止TCP服务器...")
        tcp_server.stop()
        print("TCP服务器已停止")

    except Exception as e:
        print(f"TCP服务器启动失败: {e}")
        import traceback
        traceback.print_exc()
        try:
            tcp_server.stop()
        except:
            pass

if __name__ == "__main__":
    test_tcp_server()
