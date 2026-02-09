# auth_gateway/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path('oauth/authorize', views.authorization_endpoint, name='authorize'),
    path('login', views.handle_login, name='login'),
    path('oauth/token', views.token_endpoint, name='token'),
    path('api/v4/user', views.user_info_endpoint, name='user_info'),
]