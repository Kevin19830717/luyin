#!/usr/bin/env python3
"""
TCP服务器启动脚本
启动ESP32专用TCP服务器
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

def main():
    """主函数"""
    print("=" * 60)
    print("ESP32专用TCP服务器启动器")
    print("监听地址: 10.161.105.29:8888")
    print("支持消息类型:")
    print("  类型1: 设备注册")
    print("  类型2: OPUS音频数据 -> 保存为WAV文件")
    print("  类型3: 纯文字消息 -> 直接打印到终端")
    print("  类型4: 心跳包")
    print("=" * 60)

    try:
        # 获取TCP服务器实例
        print("正在初始化TCP服务器...")
        tcp_server = get_tcp_server(host='10.161.105.29', port=8888)

        # 启动TCP服务器
        print("正在启动TCP服务器...")
        tcp_server.start()

        print("\n" + "=" * 60)
        print("TCP服务器启动成功!")
        print("等待ESP32设备连接...")
        print("连接信息和接收的消息将显示在下方")
        print("=" * 60)

        # 保持运行
        while True:
            try:
                import time
                time.sleep(1)
            except KeyboardInterrupt:
                print("\n正在停止TCP服务器...")
                tcp_server.stop()
                print("TCP服务器已停止")
                break

    except Exception as e:
        print(f"TCP服务器启动失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
