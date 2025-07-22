from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView, RedirectView
from app01 import views

urlpatterns = [
    path('', RedirectView.as_view(url='/login/', permanent=False)),
    path('admin/', admin.site.urls),
    path('', include('app01.urls')),
    path('aichat/', TemplateView.as_view(template_name='ai_chat.html')),
    path('test-api/', TemplateView.as_view(template_name='../test_api.html')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)