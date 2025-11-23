@csrf_exempt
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
        recording = Recording.objects.get(id=recording_id)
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

        # 新增一次性返回完整响应的逻辑
        stream_response = ai_service.generate_stream_response(audio_text, user_input)
        full_response = ""
        for chunk in ai_service.process_stream(stream_response):
            full_response += chunk['content']

        print(f"\n[完整响应] {full_response[:100]}...")  # 只打印前100字符避免过长
        return JsonResponse({'response': full_response})

    except Exception as e:
        print(f"[处理出错] {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)