import socket
import threading
import json
import time
import struct
import os
import logging
import asyncio
from .services.ai_service import AIService
from .services.conversation_service import conversation_service
from .services.audio_service import AudioService, XfyunTTSService

logger = logging.getLogger(__name__)

MSG_TYPE_REGISTER = 1
MSG_TYPE_AUDIO = 2
MSG_TYPE_ACK = 3
MSG_TYPE_HEARTBEAT = 4
MSG_TYPE_AI_TEXT = 6
MSG_TYPE_TTS_AUDIO = 7
MSG_TYPE_ERROR = 255

class ESP32TCPServer:
    """ESP32 TCP服务器，替代WebSocket"""

    _started_servers = set()  # 类级别的集合，记录已启动的服务器 (host:port)

    def __init__(self, host=None, port=None):
        self.host = host
        self.port = port
        self.server_socket = None
        self.running = False
        self.clients = {}  # 存储客户端连接 {client_id: socket}

        # 文件保存计数器
        self.file_counter = 0

        # 初始化服务
        self.ai_service = AIService()
        self.audio_service = AudioService()
        self.tts_service = XfyunTTSService()
        print("AudioService初始化完成")

        if host and port:
            logger.info(f"ESP32 TCP服务器初始化完成: {host}:{port}")

    def start(self):
        """启动TCP服务器"""
        server_key = f"{self.host}:{self.port}"

        # 检查是否已经启动过这个服务器
        if server_key in ESP32TCPServer._started_servers:
            print(f"TCP服务器 {server_key} 已在运行，跳过重复启动")
            return

        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(5)
            self.running = True

            # 记录已启动的服务器
            ESP32TCPServer._started_servers.add(server_key)

            logger.info(f"TCP服务器启动成功，监听 {self.host}:{self.port}")
            print(f"TCP服务器启动成功，监听 {self.host}:{self.port}")
            print("等待客户端连接...")

            # 启动服务器线程
            server_thread = threading.Thread(target=self._accept_clients, daemon=True)
            server_thread.start()

        except Exception as e:
            logger.error(f"TCP服务器启动失败: {e}")
            raise

    def stop(self):
        """停止TCP服务器"""
        self.running = False
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass

        # 关闭所有客户端连接
        for client_id, client_socket in list(self.clients.items()):
            try:
                try:
                    client_socket.shutdown(socket.SHUT_RDWR)
                except:
                    pass
                client_socket.close()
            except:
                pass

        self.clients.clear()

        # 从已启动服务器集合中移除
        server_key = f"{self.host}:{self.port}"
        ESP32TCPServer._started_servers.discard(server_key)

        logger.info("TCP服务器已停止")

    def _accept_clients(self):
        """接受客户端连接"""
        while self.running:
            try:
                client_socket, client_address = self.server_socket.accept()
                client_id = f"{client_address[0]}:{client_address[1]}"

                # 打印详细的连接信息到终端
                connection_info = "=" * 50 + "\n"
                connection_info += "新TCP客户端连接!\n"
                connection_info += "客户端ID: {0}\n".format(client_id)
                connection_info += "IP地址: {0}\n".format(client_address[0])
                connection_info += "端口: {0}\n".format(client_address[1])
                connection_info += "连接时间: {0}\n".format(time.strftime('%Y-%m-%d %H:%M:%S'))
                connection_info += "=" * 50 + "\n"

                print(connection_info, end='')
                import sys
                sys.stdout.flush()  # 强制刷新输出

                # 同时写入日志文件
                try:
                    with open('tcp_server.log', 'a', encoding='utf-8') as f:
                        f.write(connection_info)
                        f.flush()
                except:
                    pass

                logger.info(f"ESP32设备连接: {client_id}")

                # 启动客户端处理线程
                client_thread = threading.Thread(
                    target=self._handle_client,
                    args=(client_socket, client_id),
                    daemon=True
                )
                client_thread.start()

            except OSError:
                # 服务器关闭时会抛出OSError
                break
            except Exception as e:
                logger.error(f"接受客户端连接失败: {e}")
                time.sleep(1)

    def _handle_client(self, client_socket, client_id):
        self.clients[client_id] = client_socket

        client_socket.settimeout(30.0)

        try:
            while self.running:
                try:
                    header = b""
                    while len(header) < 5:
                        chunk = client_socket.recv(5 - len(header))
                        if not chunk:
                            break
                        header += chunk
                    print(f"接收到原始数据: {header.hex() if header else 'None'}")
                    if not header or len(header) != 5:
                        print(f"消息头接收失败或不完整，客户端: {client_id}")
                        break
                except socket.timeout:
                    print(f"接收消息头超时，关闭连接，客户端: {client_id}")
                    break
                except OSError:
                    break
                except Exception as e:
                    print(f"接收消息头出错: {e}，客户端: {client_id}")
                    break

                msg_length = struct.unpack('>I', header[:4])[0]
                msg_type = header[4]
                print(f"收到消息头，类型: {msg_type}, 长度: {msg_length}, 客户端: {client_id}")

                # 接收消息体
                if msg_length > 0:
                    data = b''
                    while len(data) < msg_length:
                        chunk = client_socket.recv(min(4096, msg_length - len(data)))
                        if not chunk:
                            print(f"消息体接收中断，客户端: {client_id}")
                            break
                        data += chunk
                        print(f"收到数据块，大小: {len(chunk)}, 总计: {len(data)}/{msg_length}")

                    if len(data) != msg_length:
                        print(f"消息体接收不完整，期望: {msg_length}, 实际: {len(data)}, 客户端: {client_id}")
                        break

                    print(f"消息体接收完成，开始处理消息")
                    # 处理消息
                    self._process_message(client_socket, client_id, msg_type, data)
                else:
                    print(f"收到空消息，类型: {msg_type}, 客户端: {client_id}")
                    self._process_message(client_socket, client_id, msg_type, b'')

        except Exception as e:
            logger.error(f"处理客户端 {client_id} 时出错: {e}")
        finally:
            if client_id in self.clients:
                del self.clients[client_id]
            try:
                client_socket.close()
            except:
                pass
            logger.info(f"ESP32设备断开连接: {client_id}")

    def _process_message(self, client_socket, client_id, msg_type, data):
        """处理接收到的消息"""
        print(f"收到消息，类型: {msg_type}, 数据长度: {len(data)}, 客户端: {client_id}")
        try:
            if msg_type == 1:  # 注册设备
                self._handle_device_registration(client_socket, client_id, data)
            elif msg_type == 2:  # 音频数据 (OPUS)
                self._handle_audio_data(client_socket, client_id, data)
            elif msg_type == 3:  # 纯文字消息
                self._handle_text_message(client_socket, client_id, data)
            elif msg_type == 4:  # 心跳
                self._handle_heartbeat(client_socket, client_id, data)
            else:
                print(f"未知消息类型: {msg_type} 来自客户端: {client_id}")
                logger.warning(f"未知消息类型: {msg_type}")

        except Exception as e:
            error_msg = str(e).encode('utf-8').decode('utf-8', errors='ignore')
            print(f"处理消息失败: {error_msg} 来自客户端: {client_id}")
            logger.error(f"处理消息失败: {e}")
            self._send_error_response(client_socket, f"处理失败: {error_msg}")

    def _handle_device_registration(self, client_socket, client_id, data):
        """处理设备注册"""
        try:
            device_info = json.loads(data.decode('utf-8'))
            logger.info(f"设备注册: {client_id}, 信息: {device_info}")

            # 发送注册成功响应
            response = {
                'type': 'registration_success',
                'client_id': client_id,
                'timestamp': time.time()
            }
            self._send_response(client_socket, MSG_TYPE_ACK, response)

        except Exception as e:
            logger.error(f"设备注册失败: {e}")

    def _handle_text_message(self, client_socket, client_id, data):
        """处理纯文字消息"""
        try:
            text_message = data.decode('utf-8').strip()

            # 打印文字消息到终端
            message_info = "=" * 50 + "\n"
            message_info += "收到纯文字消息!\n"
            message_info += "客户端ID: {0}\n".format(client_id)
            message_info += "消息内容: '{0}'\n".format(text_message)
            message_info += "消息长度: {0} 字符\n".format(len(text_message))
            message_info += "接收时间: {0}\n".format(time.strftime('%Y-%m-%d %H:%M:%S'))
            message_info += "=" * 50 + "\n"

            print(message_info, end='')
            import sys
            sys.stdout.flush()  # 强制刷新输出

            # 同时写入日志文件
            try:
                with open('tcp_server.log', 'a', encoding='utf-8') as f:
                    f.write(message_info)
                    f.flush()
            except:
                pass

            # 发送确认响应
            response = {
                'type': 'text_received',
                'message': text_message,
                'timestamp': time.time()
            }
            self._send_response(client_socket, MSG_TYPE_AI_TEXT, response)

        except Exception as e:
            print(f"处理文字消息失败: {str(e)} 来自客户端: {client_id}")
            logger.error(f"处理文字消息失败: {e}")

    def _handle_audio_data(self, client_socket, client_id, data):
        print(f"开始处理音频数据，客户端: {client_id}")
        try:
            sample_rate = struct.unpack('>I', data[:4])[0]
            channels = struct.unpack('>I', data[4:8])[0]
            format_len = data[8]
            format_type = data[9:9+format_len].decode('utf-8')
            audio_data = data[9+format_len:]

            print("=" * 50)
            print("接收到音频信息!")
            print(f"客户端ID: {client_id}")
            print(f"音频格式: {format_type}")
            print(f"采样率: {sample_rate} Hz")
            print(f"通道数: {channels}")
            print(f"数据大小: {len(audio_data)} bytes")
            print(f"接收时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")

            self.file_counter += 1
            file_id = self.file_counter

            received_files_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'received_files')
            received_files_dir = os.path.abspath(received_files_dir)
            os.makedirs(received_files_dir, exist_ok=True)
            wav_filename = f"对话测试文件{file_id}.wav"
            wav_filepath = os.path.join(received_files_dir, wav_filename)

            print(f"保存目录: {received_files_dir}")
            print(f"目录是否存在: {os.path.exists(received_files_dir)}")
            print(f"准备保存WAV文件: {wav_filepath}")

            text = ""
            fmt = format_type.lower()
            if fmt == 'opus':
                print("开始OPUS解码和处理...")
                text = self.audio_service.process_opus_stream_and_save(
                    audio_data,
                    sample_rate=sample_rate,
                    output_path=wav_filepath
                )
            elif fmt == 'wav':
                with open(wav_filepath, 'wb') as f:
                    f.write(audio_data)
                print("WAV文件已保存，开始语音转文字处理...")
                text = self.audio_service.process_audio_stream(
                    audio_data,
                    format_type='wav',
                    sample_rate=sample_rate,
                    channels=channels
                )
            else:
                print("使用通用音频处理流程...")
                text = self.audio_service.process_audio_stream(
                    audio_data,
                    format_type=format_type,
                    sample_rate=sample_rate,
                    channels=channels
                )

            print(f"audio_service处理完成，返回文字: '{text}'")

            if os.path.exists(wav_filepath):
                file_size = os.path.getsize(wav_filepath)
                print(f"文件大小: {file_size} bytes")
            else:
                print(f"文件保存失败! 检查路径: {wav_filepath}")

            print(f"语音转文字结果: '{text}'")
            print("=" * 50)

            ai_reply = ""
            tts_filename = ""

            if text:
                print("开始调用星火大模型生成回复...")
                try:
                    ai_reply = self.ai_service.generate_complete_response(text, "")
                    print("星火AI回复开始".center(50, "-"))
                    print(ai_reply)
                    print("星火AI回复结束".center(50, "-"))
                except Exception as e:
                    error_msg = str(e).encode('utf-8').decode('utf-8', errors='ignore')
                    ai_reply = ""
                    print(f"AI生成失败，返回空回复: {error_msg}")

                if ai_reply:
                    try:
                        tts_filename = f"AI回复文件{file_id}.mp3"
                        tts_filepath = os.path.join(received_files_dir, tts_filename)

                        def _send_tts_chunk(chunk):
                            try:
                                header = struct.pack('>I', len(chunk)) + bytes([MSG_TYPE_TTS_AUDIO])
                                client_socket.sendall(header + chunk)
                            except Exception as e2:
                                msg = str(e2).encode('utf-8').decode('utf-8', errors='ignore')
                                print(f"发送TTS音频块失败: {msg}")

                        print(f"开始调用讯飞TTS生成语音文件并流式发送: {tts_filepath}")
                        self.tts_service.tts_to_file(ai_reply, tts_filepath, on_chunk=_send_tts_chunk)
                        print(f"讯飞TTS生成完成: {tts_filepath}")
                    except Exception as e:
                        tts_filename = ""
                        error_msg = str(e).encode('utf-8').decode('utf-8', errors='ignore')
                        print(f"讯飞TTS生成失败，忽略TTS: {error_msg}")
            else:
                print("语音转文字结果为空，跳过AI调用和TTS")

            response = {
                'type': 'audio_processed',
                'text': text,
                'ai_reply': ai_reply,
                'wav_file': wav_filename,
                'tts_file': "",
                'file_id': file_id,
                'timestamp': time.time()
            }
            self._send_response(client_socket, MSG_TYPE_AI_TEXT, response)
            print("已发送AI文本响应，开始处理TTS")

            if ai_reply:
                try:
                    tts_filename = f"AI回复文件{file_id}.mp3"
                    tts_filepath = os.path.join(received_files_dir, tts_filename)

                    def _send_tts_chunk(chunk):
                        try:
                            header = struct.pack('>I', len(chunk)) + bytes([MSG_TYPE_TTS_AUDIO])
                            client_socket.sendall(header + chunk)
                        except Exception as e2:
                            msg = str(e2).encode('utf-8').decode('utf-8', errors='ignore')
                            print(f"发送TTS音频块失败: {msg}")

                    print(f"开始调用讯飞TTS生成语音文件并流式发送: {tts_filepath}")
                    self.tts_service.tts_to_file(ai_reply, tts_filepath, on_chunk=_send_tts_chunk)
                    print(f"讯飞TTS生成完成: {tts_filepath}")
                except Exception as e:
                    tts_filename = ""
                    error_msg = str(e).encode('utf-8').decode('utf-8', errors='ignore')
                    print(f"讯飞TTS生成失败，忽略TTS: {error_msg}")

            print(f"音频处理完成，客户端: {client_id}")

        except Exception as e:
            error_msg = str(e).encode('utf-8').decode('utf-8', errors='ignore')
            print(f"音频处理失败 来自客户端: {client_id}")
            print(f"错误详情: {error_msg}")
            logger.error(f"音频数据处理失败: {e}")
            self._send_error_response(client_socket, f"音频处理失败: {error_msg}")

    def _handle_chat_request(self, client_socket, client_id, data):
        """处理聊天请求"""
        try:
            chat_data = json.loads(data.decode('utf-8'))
            user_text = chat_data.get('text', '').strip()
            conversation_id = chat_data.get('conversation_id', client_id)

            logger.info(f"收到聊天请求: {client_id}, 文本: {user_text}")

            if not user_text:
                self._send_error_response(client_socket, "没有文本内容")
                return

            # 获取或创建对话上下文
            conversation = conversation_service.get_conversation(conversation_id)
            if not conversation:
                conversation = conversation_service.create_conversation(conversation_id)

            # 添加用户消息到上下文
            conversation_service.add_message(conversation_id, 'user', user_text)

            # 生成AI响应
            try:
                response_text = self.ai_service.generate_complete_response(user_text, "")
            except Exception as e:
                error_msg = str(e).encode('utf-8').decode('utf-8', errors='ignore')
                response_text = ""
                print(f"AI生成失败，返回空回复: {error_msg}")

            # 添加AI响应到上下文
            conversation_service.add_message(conversation_id, 'assistant', response_text)

            # 发送响应
            response = {
                'type': 'chat_response',
                'response': response_text,
                'conversation_id': conversation_id,
                'timestamp': time.time()
            }
            self._send_response(client_socket, MSG_TYPE_AI_TEXT, response)

        except Exception as e:
            logger.error(f"聊天请求处理失败: {e}")
            self._send_error_response(client_socket, f"聊天处理失败: {str(e)}")

    def _handle_heartbeat(self, client_socket, client_id, data):
        """处理心跳"""
        try:
            # 发送心跳响应
            response = {
                'type': 'heartbeat_ack',
                'timestamp': time.time()
            }
            self._send_response(client_socket, MSG_TYPE_HEARTBEAT, response)

        except Exception as e:
            logger.error(f"心跳处理失败: {e}")

    def _send_response(self, client_socket, msg_type, response_data):
        try:
            if client_socket is None:
                return
            try:
                if client_socket.fileno() < 0:
                    print("socket已关闭，跳过发送响应")
                    return
            except Exception:
                pass

            json_str = json.dumps(response_data, ensure_ascii=False)
            json_data = json_str.encode('utf-8')
            length = len(json_data)

            header = struct.pack('>I', length) + bytes([msg_type])
            client_socket.sendall(header + json_data)

        except Exception as e:
            logger.error(f"发送响应失败: {e}")

    def _send_error_response(self, client_socket, error_msg):
        """发送错误响应"""
        # 确保错误消息是ASCII安全的
        safe_msg = str(error_msg).encode('utf-8').decode('utf-8', errors='ignore')
        response = {
            'type': 'error',
            'message': safe_msg,
            'timestamp': time.time()
        }
        self._send_response(client_socket, MSG_TYPE_ERROR, response)

    def broadcast_message(self, message_data):
        """广播消息到所有连接的客户端"""
        for client_id, client_socket in self.clients.items():
            try:
                self._send_response(client_socket, 100, message_data)
            except Exception as e:
                logger.error(f"广播消息到 {client_id} 失败: {e}")


# 全局TCP服务器实例 - 延迟初始化
tcp_server = None

def get_tcp_server(host=None, port=None):
    """获取TCP服务器实例，延迟初始化"""
    global tcp_server
    if tcp_server is not None:
        # 检查服务器是否仍在运行，并且配置是否匹配
        if tcp_server.running and tcp_server.host == host and tcp_server.port == port:
            print(f"TCP服务器已在运行 (PID: {os.getpid()})，配置匹配，返回现有实例")
            return tcp_server
        else:
            # 配置不匹配或服务器已停止，清理并创建新实例
            try:
                tcp_server.stop()
            except:
                pass

    # 创建新实例
    tcp_server = ESP32TCPServer(host=host, port=port)
    return tcp_server
