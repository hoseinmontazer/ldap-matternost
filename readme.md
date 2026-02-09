# Mattermost LDAP OAuth Gateway

A Django-based OAuth2 gateway that enables Mattermost to authenticate users via Active Directory/LDAP using the GitLab OAuth provider pattern.

## Features

- OAuth 2.0 authorization flow (authorization code grant)
- Active Directory/LDAP authentication
- GitLab-compatible user info endpoint for Mattermost
- Automatic email extraction from AD (mail or proxyAddresses)
- Numeric user ID generation from GUID
- Docker support for easy deployment

## Prerequisites

- Python 3.12+
- Active Directory/LDAP server
- Mattermost server

## Quick Start

### 1. Clone and Setup

```bash
# Clone the repository
git clone <your-repo-url>
cd mm-ldap

# Copy environment file
cp .env.example .env

# Edit .env with your settings
nano .env
```

### 2. Configure Environment Variables

Edit `.env` file:

```env
# Django Settings
SECRET_KEY=your-random-secret-key-here
DEBUG=False
ALLOWED_HOSTS=your-domain.com,localhost

# LDAP Configuration
LDAP_SERVER_URI=ldap://192.168.0.7:389
LDAP_BASE_DN=OU=Users,DC=example,DC=com
LDAP_BIND_DN=service-account@example.com
LDAP_BIND_PASSWORD=your-ldap-password

# OAuth Configuration
OAUTH_CLIENT_ID=mattermost-client-id
OAUTH_CLIENT_SECRET=mattermost-client-secret
OAUTH_TOKEN_EXPIRY=3600
```

### 3. Run with Docker (Recommended)

```bash
# Build and start
docker-compose up -d

# View logs
docker-compose logs -f

# Stop
docker-compose down
```

### 4. Run Manually (Development)

```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements.txt

# Run migrations
python manage.py migrate

# Start development server
python manage.py runserver
```

## Configure Mattermost

1. Go to **System Console** → **Authentication** → **GitLab**
2. Enable GitLab OAuth
3. Configure:
   - **GitLab Site URL**: `http://your-gateway-domain:8000`
   - **Application ID**: `mattermost-client-id` (from .env)
   - **Application Secret Key**: `mattermost-client-secret` (from .env)
4. Save and restart Mattermost

## API Endpoints

- `GET /oauth/authorize` - Authorization endpoint (shows login page)
- `POST /login` - Login handler (LDAP authentication)
- `POST /oauth/token` - Token endpoint (exchange code for token)
- `GET /api/v4/user` - User info endpoint (GitLab-compatible)

## Testing

### Test LDAP Connection

```bash
ldapsearch -x -H "ldap://192.168.0.7:389" \
  -D "service-account@example.com" \
  -w password \
  -b "OU=Users,DC=example,DC=com" \
  "(sAMAccountName=username)"
```

### Test OAuth Flow

1. **Authorization (Browser)**:
   ```
   http://localhost:8000/oauth/authorize?response_type=code&client_id=mattermost-client-id&redirect_uri=http://localhost:8065/signup/gitlab/complete&state=test123
   ```

2. **Token Exchange**:
   ```bash
   curl -X POST "http://localhost:8000/oauth/token" \
     -u "mattermost-client-id:mattermost-client-secret" \
     -d "grant_type=authorization_code" \
     -d "code=YOUR_CODE" \
     -d "redirect_uri=http://localhost:8065/signup/gitlab/complete"
   ```

3. **User Info**:
   ```bash
   curl "http://localhost:8000/api/v4/user" \
     -H "Authorization: Bearer YOUR_TOKEN"
   ```

## Production Deployment

1. Set `DEBUG=False` in `.env`
2. Generate a strong `SECRET_KEY`
3. Set proper `ALLOWED_HOSTS`
4. Use HTTPS (configure reverse proxy like nginx)
5. Set `SESSION_COOKIE_SECURE=True` in settings.py
6. Use a production database (PostgreSQL recommended)
7. Configure proper logging

### Example nginx Configuration

```nginx
server {
    listen 443 ssl;
    server_name auth.example.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## Troubleshooting

### Email is Empty
- Check if AD has `mail` attribute
- Gateway automatically falls back to `proxyAddresses`
- If both missing, generates email as `username@domain`

### LDAP Connection Failed
- Verify LDAP server URI and port
- Check bind DN and password
- Test with `ldapsearch` command

### Invalid Session Error
- Ensure cookies are enabled
- Check `SESSION_COOKIE_SAMESITE` setting
- Verify `ALLOWED_HOSTS` includes your domain

## License

MIT

## Support

For issues and questions, please open an issue on GitHub.