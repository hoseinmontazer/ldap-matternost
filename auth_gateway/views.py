# auth_gateway/views.py
from django.shortcuts import render, redirect
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from django.http import JsonResponse, HttpResponse
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
import secrets
import json

from .ldap_client import ActiveDirectoryClient
from .models import AuthorizationCode, AccessToken
import logging

logger = logging.getLogger(__name__)

# Authorization Endpoint (GET /oauth/authorize)
@require_GET
def authorization_endpoint(request):
    """
    OAuth 2.0 Authorization Endpoint
    Expected parameters: response_type=code, client_id, redirect_uri, state
    """
    client_id = request.GET.get('client_id')
    redirect_uri = request.GET.get('redirect_uri')
    state = request.GET.get('state', '')
    
    # Validate client_id
    if client_id != settings.OAUTH_CONFIG['CLIENT_ID']:
        return JsonResponse({'error': 'invalid_client'}, status=400)
    
    # Store parameters in session
    request.session['oauth_params'] = {
        'client_id': client_id,
        'redirect_uri': redirect_uri,
        'state': state,
    }
    
    # Show login form
    return render(request, 'login.html', {
        'error': request.GET.get('error', '')
    })

# Login Handler (POST /login)
@require_POST
@csrf_exempt  # CSRF handled in the form
def handle_login(request):
    """Process LDAP authentication"""
    username = request.POST.get('username')
    password = request.POST.get('password')
    
    # Get stored OAuth parameters
    oauth_params = request.session.get('oauth_params')
    if not oauth_params:
        return JsonResponse({'error': 'invalid_session'}, status=400)
    
    # Authenticate with AD
    ldap_client = ActiveDirectoryClient()
    user_data = ldap_client.authenticate_user(username, password)
    ldap_client.close()
    
    if not user_data:
        # Authentication failed
        return redirect(f"/oauth/authorize?error=access_denied&state={oauth_params['state']}")
    
    # Store user data in session temporarily
    request.session['authenticated_user'] = user_data
    
    # Generate authorization code
    auth_code = AuthorizationCode.generate_code(
        user_data=user_data,
        client_id=oauth_params['client_id'],
        redirect_uri=oauth_params['redirect_uri']
    )
    
    # Redirect back to Mattermost with code
    redirect_url = f"{oauth_params['redirect_uri']}?code={auth_code.code}&state={oauth_params['state']}"
    return redirect(redirect_url)

# Token Endpoint (POST /oauth/token)
@require_POST
@csrf_exempt
def token_endpoint(request):
    """
    OAuth 2.0 Token Endpoint
    Expected parameters: grant_type=authorization_code, code, client_id, client_secret, redirect_uri
    """
    import base64
    
    # Get credentials from Basic Auth header or POST body
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Basic '):
        # Decode Basic Auth
        auth_decoded = base64.b64decode(auth_header[6:]).decode('utf-8')
        client_id, client_secret = auth_decoded.split(':', 1)
    else:
        # Get from POST body
        client_id = request.POST.get('client_id')
        client_secret = request.POST.get('client_secret')
    
    code = request.POST.get('code')
    grant_type = request.POST.get('grant_type')
    
    # Validate client credentials
    if (client_id != settings.OAUTH_CONFIG['CLIENT_ID'] or 
        client_secret != settings.OAUTH_CONFIG['CLIENT_SECRET']):
        return JsonResponse({'error': 'invalid_client'}, status=401)
    
    # Validate grant type
    if grant_type != 'authorization_code':
        return JsonResponse({'error': 'unsupported_grant_type'}, status=400)
    
    # Validate authorization code
    try:
        auth_code = AuthorizationCode.objects.get(code=code)
        if not auth_code.is_valid():
            return JsonResponse({'error': 'invalid_grant'}, status=400)
    except AuthorizationCode.DoesNotExist:
        return JsonResponse({'error': 'invalid_grant'}, status=400)
    
    # Generate access token
    token = secrets.token_urlsafe(48)
    expires_at = timezone.now() + timedelta(seconds=settings.OAUTH_CONFIG['TOKEN_EXPIRY'])
    
    access_token = AccessToken.objects.create(
        token=token,
        authorization_code=auth_code,
        user_data=auth_code.user_data,
        expires_at=expires_at
    )
    
    # Return token response
    return JsonResponse({
        'access_token': token,
        'token_type': 'bearer',
        'expires_in': settings.OAUTH_CONFIG['TOKEN_EXPIRY'],
        'created_at': int(timezone.now().timestamp()),
    })

# User Info Endpoint (GET /api/v4/user)
@require_GET
def user_info_endpoint(request):
    """
    GitLab-compatible User Info Endpoint
    Mattermost expects EXACTLY this format
    """
    auth_header = request.headers.get('Authorization', '')
    if not auth_header.startswith('Bearer '):
        return JsonResponse({'error': 'invalid_token'}, status=401)
    
    token = auth_header[7:]
    
    try:
        access_token = AccessToken.objects.get(token=token)
        if not access_token.is_valid():
            return JsonResponse({'error': 'invalid_token'}, status=401)
        
        user_data = access_token.user_data
        
        # Format response EXACTLY as Mattermost expects from GitLab
        return JsonResponse({
            'id': user_data['numeric_id'],  # MUST be numeric
            'username': user_data['username'],
            'email': user_data['email'],
            'name': user_data['full_name'],
            'state': 'active',
            'avatar_url': None,
            'web_url': None,
            'created_at': '2020-01-01T00:00:00Z',  # Placeholder
            'bio': None,
            'location': None,
            'public_email': user_data['email'],
            'skype': '',
            'linkedin': '',
            'twitter': '',
            'website_url': '',
            'organization': '',
            'last_sign_in_at': '2020-01-01T00:00:00Z',
            'confirmed_at': '2020-01-01T00:00:00Z',
            'last_activity_on': '2020-01-01',
            'can_create_group': True,
            'can_create_project': True,
            'two_factor_enabled': False,
            'external': False,
            'private_profile': False,
        })
    
    except AccessToken.DoesNotExist:
        return JsonResponse({'error': 'invalid_token'}, status=401)