# auth_gateway/url_rewrite.py
from django.middleware.common import MiddlewareMixin
import re

class MattermostDesktopMiddleware(MiddlewareMixin):
    """
    Fix for Mattermost Desktop App OAuth issue
    The desktop app uses a specific callback URL pattern
    """
    def process_request(self, request):
        # Check if it's the desktop app callback
        if 'redirect_uri' in request.GET:
            redirect_uri = request.GET['redirect_uri']
            # Rewrite mattermost-desktop:// callback to https
            if redirect_uri.startswith('mattermost-desktop://'):
                new_uri = redirect_uri.replace('mattermost-desktop://', 'https://')
                request.GET = request.GET.copy()
                request.GET['redirect_uri'] = new_uri
        return None