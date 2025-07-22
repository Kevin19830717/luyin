from django.http import StreamingHttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.core.exceptions import ValidationError
from django.shortcuts import render, redirect
from django.utils import timezone
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from .models import Recording, User, SpeechToText, AIChatHistory, RecordingMemo
from .services.ai_service import AIService
from .services.audio_service import AudioService
import json
import os
import logging
from uuid import uuid4

audio_service = AudioService()
ai_service = AIService()

# 内存存储对话上下文（生产环境应改用Redis）
chat_sessions = {}

# 简单的session管理
user_sessions = {}

def get_current_user(request):
    """获取当前登录用户"""
    session_id = request.session.get('user_id')
    if session_id:
        try:
            return User.objects.get(id=session_id)
        except User.DoesNotExist:
            pass
    return None

def require_auth(view_func):
    """装饰器：要求用户认证"""
    def wrapper(request, *args, **kwargs):
        user = get_current_user(request)
        if not user:
            return JsonResponse({'error': 'Authentication required'}, status=401)
        request.user = user
        return view_func(request, *args, **kwargs)
    return wrapper

# 页面视图
def login_page(request):
    """登录页面"""
    return render(request, 'login.html')

def recorder_page(request):
    """录音页面"""
    user = get_current_user(request)
    if not user:
        return redirect('/login/')
    return render(request, 'recorder.html')

# API视图
# check_user函数已删除，因为新的登录流程不再需要它

@csrf_exempt
def login_user(request):
    """用户登录/注册"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        data = json.loads(request.body)
        username = data.get('username', '').strip()
        password = data.get('password', '')
        
        if not username or not password:
            return JsonResponse({'success': False, 'message': '用户名和密码不能为空'})
        
        try:
            # 尝试获取现有用户
            user = User.objects.get(username=username)
            # 用户存在，验证密码
            if user.check_password(password):
                # 更新最后登录时间
                user.last_login = timezone.now()
                user.save()
                
                # 设置会话
                request.session['user_id'] = str(user.id)
                # 检查用户是否是今天创建的，如果是则显示欢迎新用户
                if user.created_at.date() == timezone.now().date():
                    return JsonResponse({'success': True, 'message': f'欢迎新用户 {username}！'})
                else:
                    return JsonResponse({'success': True, 'message': f'欢迎回来 {username}！'})
            else:
                return JsonResponse({'success': False, 'message': '密码错误，请重试。'})
        except User.DoesNotExist:
            # 用户不存在，创建新用户
            user = User(username=username)
            user.set_password(password)
            user.save()
            
            # 设置会话
            request.session['user_id'] = str(user.id)
            return JsonResponse({'success': True, 'message': f'欢迎新用户 {username}！账户已创建并登录成功。'})
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': f'登录失败: {str(e)}'})

@csrf_exempt
def logout_user(request):
    """用户登出"""
    request.session.flush()
    return JsonResponse({'success': True})

@csrf_exempt
def mobile_login(request):
    """手机app登录API"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            username = data.get('username')
            password = data.get('password')
            
            if not username or not password:
                return JsonResponse({
                    'success': False, 
                    'message': '用户名和密码不能为空'
                })
            
            # 查找或创建用户
            user, created = User.objects.get_or_create(
                username=username,
                defaults={'password': User.hash_password(password)}
            )
            
            if created:
                # 新用户创建成功
                return JsonResponse({
                    'success': True,
                    'message': '注册成功',
                    'user': {
                        'id': user.id,
                        'username': user.username,
                        'created_at': user.created_at.isoformat()
                    }
                })
            else:
                # 验证现有用户密码
                if user.check_password(password):
                    return JsonResponse({
                        'success': True,
                        'message': '登录成功',
                        'user': {
                            'id': user.id,
                            'username': user.username,
                            'created_at': user.created_at.isoformat()
                        }
                    })
                else:
                    return JsonResponse({
                        'success': False,
                        'message': '密码错误'
                    })
                    
        except json.JSONDecodeError:
            return JsonResponse({
                'success': False,
                'message': '请求数据格式错误'
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'登录失败: {str(e)}'
            })
    
    return JsonResponse({'success': False, 'message': '请求方法错误'})

@csrf_exempt
def mobile_upload_recording(request):
    """手机app上传录音文件API（强制要求提供原始文件名）"""
    if request.method == 'POST':
        try:
            # 获取用户信息
            username = request.POST.get('username')
            password = request.POST.get('password')
            
            if not username or not password:
                return JsonResponse({
                    'success': False,
                    'message': '用户名和密码不能为空'
                })
            
            # 验证用户
            try:
                user = User.objects.get(username=username)
                if not user.check_password(password):
                    return JsonResponse({
                        'success': False,
                        'message': '用户验证失败'
                    })
            except User.DoesNotExist:
                return JsonResponse({
                    'success': False,
                    'message': '用户不存在'
                })
            
            # 获取上传的文件
            uploaded_file = request.FILES.get('recording')
            if not uploaded_file:
                return JsonResponse({
                    'success': False,
                    'message': '没有上传文件'
                })
            
            # 强制要求客户端提供文件名
            filename = request.POST.get('filename')
            if not filename:
                return JsonResponse({
                    'success': False,
                    'message': '必须提供文件名参数'
                })
            
            # 检查文件类型
            allowed_extensions = ['.wav', '.mp3', '.m4a', '.aac']
            file_extension = os.path.splitext(filename)[1].lower()
            if file_extension not in allowed_extensions:
                return JsonResponse({
                    'success': False,
                    'message': f'不支持的文件格式，支持的格式: {", ".join(allowed_extensions)}'
                })
            
            # 保存文件
            import tempfile
            with tempfile.NamedTemporaryFile(delete=False, suffix=file_extension) as temp_file:
                for chunk in uploaded_file.chunks():
                    temp_file.write(chunk)
                temp_file_path = temp_file.name
            
            try:
                # 创建录音记录（使用客户端提供的原始文件名，不进行自动命名）
                recording, created = Recording.create_from_file(temp_file_path, user=user, filename=filename)
                
                return JsonResponse({
                    'success': True,
                    'message': '文件上传成功',
                    'recording': {
                        'id': recording.id_int,
                        'filename': recording.name,
                        'created_at': recording.created_at.isoformat(),
                        'duration': recording.duration
                    }
                })
                
            except Exception as e:
                # 清理临时文件
                if os.path.exists(temp_file_path):
                    os.unlink(temp_file_path)
                return JsonResponse({
                    'success': False,
                    'message': f'创建录音记录失败: {str(e)}'
                })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'上传失败: {str(e)}'
            })
    
    return JsonResponse({'success': False, 'message': '请求方法错误'})

@csrf_exempt
def user_info(request):
    """获取当前用户信息"""
    user = get_current_user(request)
    if user:
        return JsonResponse({
            'authenticated': True,
            'user': {
                'id': user.id,
                'username': user.username
            }
        })
    else:
        return JsonResponse({'authenticated': False})
@csrf_exempt
@require_auth
def ai_process(request, recording_id):
    """
    流式AI处理接口（带终端日志）
    POST /api/recordings/<uuid:recording_id>/ai/
    """
    try:
        # 解析请求数据
        data = json.loads(request.body)
        user_input = data.get('user_input', '')
        print(f"\n{'=' * 50}\n[新请求] 录音ID: {recording_id} | 用户输入: {user_input}")

        # 获取录音和转写文本
        recording = Recording.objects.get(id=recording_id, user=request.user)
        audio_text = audio_service.convert_to_text(recording.physical_path)
        print(f"[音频转文字结果]\n{audio_text}\n{'-' * 30}")

        # def event_stream():
        #     """生成SSE事件流"""
        #     stream_response = ai_service.generate_stream_response(audio_text, user_input)
        #
        #     for processed in ai_service.process_stream(stream_response):
        #         # 添加日志，确认chunk已发送到前端
        #         print(f"[发送到前端] Chunk: {processed['content'][:50]}... | Finished: {processed['finished']}")
        #         yield f"data: {json.dumps({
        #             'text': processed['content'],
        #             'finished': processed['finished']
        #         })}\n\n"
        #
        # return StreamingHttpResponse(
        #     event_stream(),
        #     content_type='text/event-stream',
        #     headers={'X-Accel-Buffering': 'no'}
        # )

        # 获取完整响应
        full_response = ai_service.generate_complete_response(audio_text, user_input)
        print(f"[完整响应]\n{full_response}")
        
        # 保存AI对话历史到数据库
        ai_chat = AIChatHistory.objects.create(
            recording=recording,
            user_message=user_input,
            ai_response=full_response
        )

        return JsonResponse({
            'status': 'success',
            'response': full_response,
            'finished': True,
            'chat_id': ai_chat.id,
            'created_at': ai_chat.created_at.isoformat()
        })

    except Exception as e:
        print(f"[处理出错] {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_auth
def delete_recording(request, recording_id):
    try:
        recording = Recording.objects.get(id=recording_id, user=request.user)
        recording.delete()  # 会触发模型的delete()方法
        return JsonResponse({'status': 'success'})
    except Recording.DoesNotExist:
        return JsonResponse({'error': 'Recording not found'}, status=404)


@csrf_exempt
@require_auth
def rename_recording(request, recording_id):
    try:
        data = json.loads(request.body)
        new_name = data.get('new_name')

        recording = Recording.objects.get(id=recording_id, user=request.user)
        recording.name = new_name
        recording.save()

        return JsonResponse({'status': 'success'})
    except Recording.DoesNotExist:
        return JsonResponse({'error': 'Recording not found'}, status=404)

@csrf_exempt
@require_auth
def recording_list(request):
    recordings = Recording.objects.filter(user=request.user).values('id', 'name', 'file_path', 'duration')
    return JsonResponse({'recordings': list(recordings)})


@csrf_exempt
def init_recordings(request):
    from .file_watcher.watcher import RecordingEventHandler
    RecordingEventHandler()._sync_existing_files()
    return JsonResponse({'status': 'initialized'})


def notify_frontend(recording_id):
    """通知前端有新录音"""
    channel_layer = get_channel_layer()
    recording = Recording.objects.get(id=recording_id)
    async_to_sync(channel_layer.group_send)(
        "recordings",
        {
            "type": "recording.update",
            "data": {
                'id': str(recording.id),
                'name': recording.name,
                'duration': recording.duration,
                'filePath': recording.file_path
            }
        }
    )


@csrf_exempt
@require_auth
def convert_audio(request, recording_id):
    try:
        recording = Recording.objects.get(id=recording_id, user=request.user)
        text = audio_service.convert_to_text(recording.physical_path)
        
        # 保存或更新语音转文字结果到数据库
        speech_text, created = SpeechToText.objects.update_or_create(
            recording=recording,
            defaults={'text_content': text}
        )
        
        return JsonResponse({
            'status': 'success',
            'text': text,
            'created_at': speech_text.created_at.isoformat(),
            'updated_at': speech_text.updated_at.isoformat()
        })
    except Recording.DoesNotExist:
        return JsonResponse({'error': 'Recording not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


@csrf_exempt
@require_auth
def get_speech_text(request, recording_id):
    """获取语音转文字结果"""
    try:
        recording = Recording.objects.get(id=recording_id, user=request.user)
        try:
            speech_text = recording.speech_text
            return JsonResponse({
                'status': 'success',
                'text': speech_text.text_content,
                'created_at': speech_text.created_at.isoformat(),
                'updated_at': speech_text.updated_at.isoformat()
            })
        except SpeechToText.DoesNotExist:
            return JsonResponse({
                'status': 'success',
                'text': None,
                'message': '尚未进行语音转文字'
            })
    except Recording.DoesNotExist:
        return JsonResponse({'error': 'Recording not found'}, status=404)


@csrf_exempt
@require_auth
def get_ai_chat_history(request, recording_id):
    """获取AI对话历史"""
    try:
        recording = Recording.objects.get(id=recording_id, user=request.user)
        ai_chats = recording.ai_chats.all().order_by('created_at')
        
        chat_history = []
        for chat in ai_chats:
            chat_history.append({
                'id': chat.id,
                'user_message': chat.user_message,
                'ai_response': chat.ai_response,
                'created_at': chat.created_at.isoformat()
            })
        
        return JsonResponse({
            'status': 'success',
            'chat_history': chat_history
        })
    except Recording.DoesNotExist:
        return JsonResponse({'error': 'Recording not found'}, status=404)


@csrf_exempt
@require_auth
def clear_ai_chat_history(request, recording_id):
    """清除AI对话历史"""
    try:
        recording = Recording.objects.get(id=recording_id, user=request.user)
        deleted_count = recording.ai_chats.all().delete()[0]
        
        return JsonResponse({
            'status': 'success',
            'message': f'已删除 {deleted_count} 条对话记录'
        })
    except Recording.DoesNotExist:
        return JsonResponse({'error': 'Recording not found'}, status=404)


@csrf_exempt
@require_auth
def save_memo(request, recording_id):
    """保存备忘录"""
    try:
        data = json.loads(request.body)
        content = data.get('content', '')
        
        recording = Recording.objects.get(id=recording_id, user=request.user)
        
        # 保存或更新备忘录
        memo, created = RecordingMemo.objects.update_or_create(
            recording=recording,
            defaults={'content': content}
        )
        
        return JsonResponse({
            'status': 'success',
            'message': '备忘录保存成功',
            'created_at': memo.created_at.isoformat(),
            'updated_at': memo.updated_at.isoformat()
        })
    except Recording.DoesNotExist:
        return JsonResponse({'error': 'Recording not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


@csrf_exempt
@require_auth
def get_memo(request, recording_id):
    """获取备忘录内容"""
    try:
        recording = Recording.objects.get(id=recording_id, user=request.user)
        try:
            memo = recording.memo
            return JsonResponse({
                'status': 'success',
                'content': memo.content,
                'created_at': memo.created_at.isoformat(),
                'updated_at': memo.updated_at.isoformat()
            })
        except RecordingMemo.DoesNotExist:
            return JsonResponse({
                'status': 'success',
                'content': '',
                'message': '尚未创建备忘录'
            })
    except Recording.DoesNotExist:
        return JsonResponse({'error': 'Recording not found'}, status=404)


@csrf_exempt
@require_auth
def search_recordings(request):
    """搜索已转文字的录音"""
    try:
        keyword = request.GET.get('keyword', '').strip()
        if not keyword:
            return JsonResponse({
                'status': 'success',
                'results': [],
                'message': '请输入搜索关键词'
            })
        
        # 搜索包含关键词的语音转文字记录
        speech_texts = SpeechToText.objects.filter(
            recording__user=request.user,
            text_content__icontains=keyword
        ).select_related('recording')
        
        results = []
        for speech_text in speech_texts:
            recording = speech_text.recording
            text_content = speech_text.text_content
            
            # 查找关键词在文本中的位置并提取上下文
            keyword_lower = keyword.lower()
            text_lower = text_content.lower()
            
            # 找到所有匹配位置
            matches = []
            start = 0
            while True:
                pos = text_lower.find(keyword_lower, start)
                if pos == -1:
                    break
                
                # 提取上下文（前后各30个字符）
                context_start = max(0, pos - 30)
                context_end = min(len(text_content), pos + len(keyword) + 30)
                
                context = text_content[context_start:context_end]
                
                # 在上下文中高亮关键词
                highlighted_context = context.replace(
                    text_content[pos:pos+len(keyword)],
                    f'<mark>{text_content[pos:pos+len(keyword)]}</mark>'
                )
                
                # 添加省略号
                if context_start > 0:
                    highlighted_context = '...' + highlighted_context
                if context_end < len(text_content):
                    highlighted_context = highlighted_context + '...'
                
                matches.append({
                    'position': pos,
                    'context': highlighted_context
                })
                
                start = pos + 1
            
            results.append({
                'recording_id': recording.id,
                'recording_name': recording.name,
                'duration': recording.duration,
                'file_path': recording.file_path,
                'matches': matches,
                'match_count': len(matches),
                'created_at': speech_text.created_at.isoformat()
            })
        
        return JsonResponse({
            'status': 'success',
            'results': results,
            'total_count': len(results),
            'keyword': keyword
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)

