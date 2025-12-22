from django.core.management.commands.runserver import Command as RunserverCommand
from django.core.management import call_command
from ...tcp_server import get_tcp_server
import threading
import signal
import sys
import time
import os
import tempfile

class Command(RunserverCommand):
    """扩展的runserver命令，同时启动TCP服务器"""

    # 使用临时文件作为标志，确保TCP服务器只启动一次
    _tcp_server_lock_file = os.path.join(tempfile.gettempdir(), 'django_tcp_server.lock')

    help = '启动Django开发服务器和ESP32 TCP服务器'

    def add_arguments(self, parser):
        super().add_arguments(parser)
        parser.add_argument(
            '--tcp-port',
            type=int,
            default=8888,
            help='TCP服务器端口 (默认: 8888)',
        )
        parser.add_argument(
            '--tcp-host',
            type=str,
            default='192.168.168.250',
            help='TCP服务器主机地址 (默认: 192.168.168.250)',
        )

    def handle(self, *args, **options):
        # 获取TCP服务器配置
        tcp_host = options.get('tcp_host', '192.168.168.250')
        tcp_port = options.get('tcp_port', 8888)

        # 检查锁文件和进程状态
        tcp_server_started = False
        if os.path.exists(Command._tcp_server_lock_file):
            try:
                with open(Command._tcp_server_lock_file, 'r') as f:
                    content = f.read().strip().split('\n')
                    if len(content) >= 2:
                        pid = int(content[0])
                        host_port = content[1]

                        # 检查进程是否还存在
                        try:
                            os.kill(pid, 0)  # 发送信号0来检查进程是否存在
                            # 进程存在，检查端口是否相同
                            if host_port == f"{tcp_host}:{tcp_port}":
                                tcp_server_started = True
                                self.stdout.write(f'TCP服务器已在运行 (PID: {pid}): {host_port}')
                            else:
                                # 端口不同，允许启动新的服务器，但先清理旧锁文件
                                self.stdout.write(f'检测到不同端口的TCP服务器运行中 (PID: {pid}): {host_port}，将启动新服务器')
                                try:
                                    os.remove(Command._tcp_server_lock_file)
                                except:
                                    pass
                        except OSError:
                            # 进程不存在，清理锁文件
                            self.stdout.write(f'检测到无效锁文件 (进程 {pid} 不存在)，清理锁文件')
                            try:
                                os.remove(Command._tcp_server_lock_file)
                            except:
                                pass
            except Exception as e:
                self.stdout.write(f'读取锁文件失败: {e}，清理锁文件')
                try:
                    os.remove(Command._tcp_server_lock_file)
                except:
                    pass

        if not tcp_server_started:
            # 创建锁文件
            try:
                with open(Command._tcp_server_lock_file, 'w') as f:
                    f.write(f"{os.getpid()}\n{tcp_host}:{tcp_port}")
                self.stdout.write(f'创建TCP服务器锁文件: {tcp_host}:{tcp_port} (PID: {os.getpid()})')

                # 获取TCP服务器实例并配置
                tcp_server_instance = get_tcp_server(host=tcp_host, port=tcp_port)

                # 启动TCP服务器线程
                def start_tcp_server():
                    try:
                        tcp_server_instance.start()
                        # 保持TCP服务器运行
                        while True:
                            time.sleep(1)
                    except KeyboardInterrupt:
                        tcp_server_instance.stop()

                tcp_thread = threading.Thread(target=start_tcp_server, daemon=True)
                tcp_thread.start()

                # 等待TCP服务器启动完成
                time.sleep(2)

                # 设置信号处理器，在程序退出时停止TCP服务器
                def signal_handler(signum, frame):
                    self.stdout.write(self.style.WARNING('正在停止TCP服务器...'))
                    if hasattr(self, 'tcp_server_instance') and self.tcp_server_instance:
                        self.tcp_server_instance.stop()
                    # 清理锁文件
                    try:
                        os.remove(Command._tcp_server_lock_file)
                    except:
                        pass
                    sys.exit(0)

                signal.signal(signal.SIGINT, signal_handler)
                signal.signal(signal.SIGTERM, signal_handler)

                # 保存TCP服务器实例供后续使用
                self.tcp_server_instance = tcp_server_instance
            except Exception as e:
                # 如果启动失败，清理锁文件
                try:
                    os.remove(Command._tcp_server_lock_file)
                except:
                    pass
                raise e
        else:
            # TCP服务器已经启动，读取锁文件信息
            try:
                with open(Command._tcp_server_lock_file, 'r') as f:
                    content = f.read().strip()
                    self.stdout.write(f'TCP服务器已在运行: {content}')
            except:
                pass
            self.tcp_server_instance = None

        # TCP服务器启动信息已在tcp_server.start()中打印，这里不再重复打印

        # 启动标准的Django开发服务器
        try:
            super().handle(*args, **options)
        finally:
            # 确保TCP服务器被停止（如果存在的话）
            if hasattr(self, 'tcp_server_instance') and self.tcp_server_instance:
                self.tcp_server_instance.stop()
                # 清理锁文件
                try:
                    os.remove(Command._tcp_server_lock_file)
                except:
                    pass
