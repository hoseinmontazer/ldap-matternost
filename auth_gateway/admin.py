# auth_gateway/admin.py
from django.contrib import admin
from .models import AuthorizationCode, AccessToken

@admin.register(AuthorizationCode)
class AuthorizationCodeAdmin(admin.ModelAdmin):
    list_display = ['code', 'client_id', 'created_at', 'expires_at']
    search_fields = ['code', 'client_id']

@admin.register(AccessToken)
class AccessTokenAdmin(admin.ModelAdmin):
    list_display = ['token', 'expires_at', 'is_valid']
    search_fields = ['token']