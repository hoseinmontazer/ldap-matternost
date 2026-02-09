# auth_gateway/ldap_client.py
import ldap
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

class ActiveDirectoryClient:
    def __init__(self):
        self.config = settings.LDAP_CONFIG
        self.connection = None
        
    def connect(self):
        """Establish connection to AD server"""
        try:
            self.connection = ldap.initialize(self.config['SERVER_URI'])
            self.connection.set_option(ldap.OPT_REFERRALS, 0)
            self.connection.set_option(ldap.OPT_PROTOCOL_VERSION, 3)
            self.connection.set_option(ldap.OPT_NETWORK_TIMEOUT, 10)
            
            # Bind with service account
            self.connection.simple_bind_s(
                self.config['BIND_DN'], 
                self.config['BIND_PASSWORD']
            )
            return True
        except ldap.SERVER_DOWN:
            logger.error("Cannot connect to LDAP server")
            return False
        except ldap.INVALID_CREDENTIALS:
            logger.error("Invalid LDAP service account credentials")
            return False
    
    def authenticate_user(self, username, password):
        """Authenticate a user against AD"""
        try:
            if not self.connection:
                self.connect()
            
            # Search for user
            search_filter = f"(&{self.config['USER_FILTER']}({self.config['USER_SEARCH_ATTR']}={username}))"
            results = self.connection.search_s(
                self.config['BASE_DN'],
                ldap.SCOPE_SUBTREE,
                search_filter,
                ['displayName', 'mail', 'sAMAccountName', 'objectGUID', 'employeeNumber', 'proxyAddresses']
            )
            
            if not results:
                return None
            
            user_dn, user_attrs = results[0]
            
            # Try to bind with user's credentials
            user_conn = ldap.initialize(self.config['SERVER_URI'])
            user_conn.set_option(ldap.OPT_REFERRALS, 0)
            user_conn.simple_bind_s(user_dn, password)
            user_conn.unbind()
            
            # Extract attributes
            guid_bytes = user_attrs.get('objectGUID', [b''])[0]
            username = user_attrs.get('sAMAccountName', [b''])[0].decode('utf-8')
            
            # Get email from mail attribute or proxyAddresses
            email = user_attrs.get('mail', [b''])[0].decode('utf-8') if user_attrs.get('mail', [b''])[0] else ''
            
            if not email and user_attrs.get('proxyAddresses'):
                # Extract primary SMTP address from proxyAddresses
                for proxy in user_attrs.get('proxyAddresses', []):
                    proxy_str = proxy.decode('utf-8')
                    if proxy_str.startswith('SMTP:'):  # Primary address (uppercase SMTP)
                        email = proxy_str[5:]  # Remove 'SMTP:' prefix
                        break
            
            # Generate email if still missing (Mattermost requires email)
            if not email:
                # Extract domain from BASE_DN (DC=example,DC=com -> example.com)
                domain_parts = [part.split('=')[1] for part in self.config['BASE_DN'].split(',') if part.strip().startswith('DC=')]
                domain = '.'.join(domain_parts) if domain_parts else 'example.com'
                email = f"{username}@{domain}"
            
            user_data = {
                'dn': user_dn,
                'username': username,
                'email': email,
                'full_name': user_attrs.get('displayName', [b''])[0].decode('utf-8'),
                'guid': guid_bytes.hex() if guid_bytes else None,  # Convert bytes to hex string
                'employee_number': user_attrs.get('employeeNumber', [b''])[0].decode('utf-8') if user_attrs.get('employeeNumber') else None,
            }
            
            # Generate numeric ID (CRITICAL for Mattermost)
            user_data['numeric_id'] = self._generate_numeric_id(user_data)
            
            return user_data
            
        except ldap.INVALID_CREDENTIALS:
            return None
        except Exception as e:
            logger.error(f"LDAP authentication error: {str(e)}")
            return None
    
    def _generate_numeric_id(self, user_data):
        """Generate a unique numeric ID from user data"""
        import hashlib
        
        # Strategy 1: Use employeeNumber if available and numeric
        if user_data['employee_number'] and user_data['employee_number'].isdigit():
            return int(user_data['employee_number'])
        
        # Strategy 2: Generate from GUID (most reliable)
        if user_data['guid']:
            # GUID is now a hex string, hash it
            hash_object = hashlib.sha256(user_data['guid'].encode())
            hash_hex = hash_object.hexdigest()
            # Take first 8 characters for a reasonable integer
            return int(hash_hex[:8], 16) % 1000000000
        
        # Strategy 3: Fallback - hash username
        hash_object = hashlib.sha256(user_data['username'].encode())
        hash_hex = hash_object.hexdigest()
        return int(hash_hex[:8], 16) % 1000000000
    
    def close(self):
        """Close LDAP connection"""
        if self.connection:
            self.connection.unbind()