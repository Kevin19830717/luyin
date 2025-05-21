from django.urls import path
from . import views

urlpatterns = [
    path('init/', views.init_recording),
    path('recordings/', views.recording_list),
    path('recordings/<uuid:recording_id>/convert/', views.convert_audio),
    path('recordings/<uuid:recording_id>/ai/', views.ai_process),
    path('recordings/<uuid:recording_id>/delete/', views.delete_recording),
    path('recordings/<uuid:recording_id>/rename/', views.rename_recording),
]