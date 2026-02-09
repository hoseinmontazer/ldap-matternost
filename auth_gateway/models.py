# auth_gateway/models.py
from django.db import models
import secrets
import time

class AuthorizationCode(models.Model):
    code = models.CharField(max_length=100, unique=True)
    user_data = models.JSONField()  # Stores user info from LDAP
    client_id = models.CharField(max_length=100)
    redirect_uri = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    
    def is_valid(self):
        from django.utils import timezone
        return timezone.now() < self.expires_at
    
    @classmethod
    def generate_code(cls, user_data, client_id, redirect_uri):
        """Generate a new authorization code"""
        from django.utils import timezone
        from datetime import timedelta
        
        code = secrets.token_urlsafe(32)
        expires_at = timezone.now() + timedelta(minutes=10)
        
        return cls.objects.create(
            code=code,
            user_data=user_data,
            client_id=client_id,
            redirect_uri=redirect_uri,
            expires_at=expires_at
        )

class AccessToken(models.Model):
    token = models.CharField(max_length=100, unique=True)
    authorization_code = models.OneToOneField(AuthorizationCode, on_delete=models.CASCADE)
    user_data = models.JSONField()
    expires_at = models.DateTimeField()
    
    def is_valid(self):
        from django.utils import timezone
        return timezone.now() < self.expires_at