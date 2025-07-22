from django.urls import path
from . import views

urlpatterns = [
    # 页面路由
    path('login/', views.login_page, name='login'),
    path('recorder/', views.recorder_page, name='recorder'),
    
    # API路由
    path('api/login/', views.login_user),
    path('api/logout/', views.logout_user),
    path('api/mobile-login/', views.mobile_login),
    path('api/mobile-upload/', views.mobile_upload_recording),
    path('api/user-info/', views.user_info),
    
    # 录音相关API
    path('api/init/', views.init_recordings),
    path('api/recordings/', views.recording_list),
    path('api/recordings/<uuid:recording_id>/convert/', views.convert_audio),
    path('api/recordings/<uuid:recording_id>/ai/', views.ai_process),
    path('api/recordings/<uuid:recording_id>/delete/', views.delete_recording),
    path('api/recordings/<uuid:recording_id>/rename/', views.rename_recording),
    
    # 数据获取和保存API
    path('api/recordings/<uuid:recording_id>/speech-text/', views.get_speech_text),
    path('api/recordings/<uuid:recording_id>/ai-history/', views.get_ai_chat_history),
    path('api/recordings/<uuid:recording_id>/ai-history/clear/', views.clear_ai_chat_history),
    path('api/recordings/<uuid:recording_id>/memo/', views.get_memo),
    path('api/recordings/<uuid:recording_id>/memo/save/', views.save_memo),
    path('api/recordings/search/', views.search_recordings, name='search_recordings'),
]