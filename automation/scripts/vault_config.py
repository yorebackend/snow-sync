#!/usr/bin/env python3
"""
Vault Configuration and Secret Management

This script handles HashiCorp Vault integration for the Tenable data ingestion pipeline,
providing secure credential management and secret retrieval.
"""

import os
import sys
import logging
import json
from typing import Dict, Any, Optional
from pathlib import Path

try:
    import hvac
except ImportError:
    print("❌ hvac (HashiCorp Vault client) not installed. Run: pip install hvac")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class VaultSecretManager:
    """Manages secrets stored in HashiCorp Vault"""
    
    def __init__(self, vault_url: str = None, auth_method: str = "jwt", environment: str = "dev"):
        """
        Initialize Vault client
        
        Args:
            vault_url: Vault server URL (default: from VAULT_ADDR env var)
            auth_method: Authentication method (jwt, token, userpass, approle)
            environment: Environment (dev, prod)
        """
        self.vault_url = vault_url or os.getenv('VAULT_ADDR', 'https://vault.your-company.com')
        # Alternative common Vault URLs to try:
        # - https://vault.internal.company.com
        # - https://secrets.company.com  
        # - https://vault.aws.company.com
        # Contact your platform/DevOps team for the correct Vault URL
        self.auth_method = auth_method
        self.environment = environment
        self.client = None
        self.authenticated = False
        
        # Enterprise Vault paths for different secret types
        self.secret_paths = {
            'tenable': f'secrets/cip/appsec/{environment}/tenable-data-ingestion/api',
            'snowflake': f'secrets/cip/appsec/{environment}/tenable-data-ingestion/snowflake'
        }
        
        # Snowflake connection configuration
        self.snowflake_config = {
            'account': 'COMPANY-COMPANY_AWS_US_WEST_2',
            'user': f'SEC_DEPLOYER_{environment.upper()}_SA',
            'authenticator': 'SNOWFLAKE_JWT',
            'role': f'SEC_DEPLOYER_{environment.upper()}_ROLE',
            'warehouse': 'ANALYTICS_WH_XS',
            'database': f'SEC_VULNMGMT_{environment.upper()}',
            'schema': 'RAW'
        }
    
    def connect(self) -> bool:
        """
        Connect to Vault server
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            logger.info(f"🔌 Connecting to Vault at {self.vault_url}")
            self.client = hvac.Client(url=self.vault_url)
            
            # Check if Vault is accessible
            if not self.client.sys.is_initialized():
                logger.error("❌ Vault is not initialized")
                return False
                
            if self.client.sys.is_sealed():
                logger.error("❌ Vault is sealed")
                return False
                
            logger.info("✅ Successfully connected to Vault")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to connect to Vault: {e}")
            return False
    
    def authenticate(self) -> bool:
        """
        Authenticate with Vault using configured method
        
        Returns:
            True if authentication successful, False otherwise
        """
        try:
            if self.auth_method == "jwt":
                return self._auth_jwt()
            elif self.auth_method == "token":
                return self._auth_token()
            elif self.auth_method == "userpass":
                return self._auth_userpass()
            elif self.auth_method == "approle":
                return self._auth_approle()
            else:
                logger.error(f"❌ Unsupported auth method: {self.auth_method}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Authentication failed: {e}")
            return False
    
    def _auth_jwt(self) -> bool:
        """Authenticate using GitLab JWT token (Enterprise method)"""
        jwt_token = os.getenv('CI_JOB_JWT_V2')
        
        if not jwt_token:
            logger.error("❌ No JWT token found. Set CI_JOB_JWT_V2 environment variable")
            return False
        
        try:
            logger.info("🔑 Authenticating with Vault using JWT...")
            
            auth_response = self.client.auth.jwt.login(
                role='appsec_lower',  # Enterprise role for security team
                jwt=jwt_token
            )
            
            if not auth_response:
                logger.error("❌ JWT authentication failed")
                return False
            
            logger.info("✅ Successfully authenticated with Vault using JWT")
            self.authenticated = True
            return True
            
        except Exception as e:
            logger.error(f"❌ JWT authentication failed: {e}")
            return False
    
    def _auth_token(self) -> bool:
        """Authenticate using Vault token"""
        token = os.getenv('VAULT_TOKEN')
        if not token:
            # Try reading from file
            token_file = Path.home() / '.vault-token'
            if token_file.exists():
                token = token_file.read_text().strip()
        
        if not token:
            logger.error("❌ No Vault token found. Set VAULT_TOKEN env var or ~/.vault-token file")
            return False
        
        self.client.token = token
        
        # Verify token is valid
        if not self.client.is_authenticated():
            logger.error("❌ Invalid Vault token")
            return False
        
        logger.info("✅ Authenticated with Vault using token")
        self.authenticated = True
        return True
    
    def _auth_userpass(self) -> bool:
        """Authenticate using username/password"""
        username = os.getenv('VAULT_USERNAME')
        password = os.getenv('VAULT_PASSWORD')
        
        if not username or not password:
            logger.error("❌ VAULT_USERNAME and VAULT_PASSWORD required for userpass auth")
            return False
        
        auth_response = self.client.auth.userpass.login(
            username=username,
            password=password
        )
        
        if not auth_response:
            logger.error("❌ Userpass authentication failed")
            return False
        
        logger.info(f"✅ Authenticated with Vault using userpass for {username}")
        self.authenticated = True
        return True
    
    def _auth_approle(self) -> bool:
        """Authenticate using AppRole"""
        role_id = os.getenv('VAULT_ROLE_ID')
        secret_id = os.getenv('VAULT_SECRET_ID')
        
        if not role_id or not secret_id:
            logger.error("❌ VAULT_ROLE_ID and VAULT_SECRET_ID required for approle auth")
            return False
        
        auth_response = self.client.auth.approle.login(
            role_id=role_id,
            secret_id=secret_id
        )
        
        if not auth_response:
            logger.error("❌ AppRole authentication failed")
            return False
        
        logger.info("✅ Authenticated with Vault using AppRole")
        self.authenticated = True
        return True
    
    def get_secret(self, path: str, key: str = None) -> Dict[str, Any]:
        """
        Retrieve secret from Vault
        
        Args:
            path: Secret path in Vault
            key: Specific key within the secret (optional)
            
        Returns:
            Secret data dictionary
        """
        if not self.authenticated:
            raise Exception("Not authenticated with Vault")
        
        try:
            logger.debug(f"🔍 Retrieving secret from {path}")
            
            # Try KV v2 first, then KV v1
            try:
                response = self.client.secrets.kv.v2.read_secret_version(path=path)
                secret_data = response['data']['data']
            except:
                response = self.client.secrets.kv.v1.read_secret(path=path)
                secret_data = response['data']
            
            if key:
                if key not in secret_data:
                    raise KeyError(f"Key '{key}' not found in secret at {path}")
                return {key: secret_data[key]}
            
            logger.debug(f"✅ Retrieved secret from {path}")
            return secret_data
            
        except Exception as e:
            logger.error(f"❌ Failed to retrieve secret from {path}: {e}")
            raise
    
    def get_tenable_credentials(self) -> Dict[str, str]:
        """
        Get Tenable API credentials from Vault
        
        Returns:
            Dictionary with access_key and secret_key
        """
        path = self.secret_paths['tenable']
        
        try:
            secret_data = self.get_secret(path)
            
            # Handle enterprise JSON format - secrets stored as JSON string
            if 'api' in secret_data:
                api_secrets = json.loads(secret_data['api'])
            else:
                api_secrets = secret_data
            
            required_keys = ['access_key', 'secret_key']
            missing_keys = [key for key in required_keys if key not in api_secrets]
            
            if missing_keys:
                raise KeyError(f"Missing required Tenable credentials: {missing_keys}")
            
            logger.info(f"✅ Retrieved Tenable credentials for {self.environment}")
            return {
                'TENABLE_ACCESS_KEY': api_secrets['access_key'],
                'TENABLE_SECRET_KEY': api_secrets['secret_key']
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to get Tenable credentials: {e}")
            raise
    
    def get_snowflake_credentials(self) -> Dict[str, str]:
        """
        Get Snowflake connection details from Vault (JWT-based authentication)
        
        Returns:
            Dictionary with Snowflake connection parameters
        """
        path = self.secret_paths['snowflake']
        
        try:
            secret_data = self.get_secret(path)
            
            # Handle enterprise JSON format - secrets stored as JSON string
            if 'secrets' in secret_data:
                snowflake_secrets = json.loads(secret_data['secrets'])
            else:
                snowflake_secrets = secret_data
            
            # Extract private key and passphrase for JWT authentication
            private_key = snowflake_secrets.get('private_key', '')
            passphrase = snowflake_secrets.get('passphrase', '')
            
            if not private_key:
                raise KeyError("Missing private_key in Snowflake secrets")
            
            logger.info(f"✅ Retrieved Snowflake credentials for {self.environment}")
            
            # Return enterprise-standard Snowflake configuration
            return {
                'SNOWFLAKE_ACCOUNT': self.snowflake_config['account'],
                'SNOWFLAKE_USER': self.snowflake_config['user'],
                'SNOWFLAKE_AUTHENTICATOR': self.snowflake_config['authenticator'],
                'SNOWFLAKE_PRIVATE_KEY': private_key,
                'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE': passphrase,
                'SNOWFLAKE_ROLE': self.snowflake_config['role'],
                'SNOWFLAKE_WAREHOUSE': self.snowflake_config['warehouse'],
                'SNOWFLAKE_DATABASE': self.snowflake_config['database'],
                'SNOWFLAKE_SCHEMA': self.snowflake_config['schema']
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to get Snowflake credentials: {e}")
            raise
    
    def store_secret(self, path: str, secret_data: Dict[str, Any]) -> bool:
        """
        Store secret in Vault (useful for initial setup)
        
        Args:
            path: Secret path in Vault
            secret_data: Secret data to store
            
        Returns:
            True if successful, False otherwise
        """
        if not self.authenticated:
            raise Exception("Not authenticated with Vault")
        
        try:
            logger.info(f"📝 Storing secret at {path}")
            
            # Try KV v2 first, then KV v1
            try:
                self.client.secrets.kv.v2.create_or_update_secret(
                    path=path,
                    secret=secret_data
                )
            except:
                self.client.secrets.kv.v1.create_or_update_secret(
                    path=path,
                    secret=secret_data
                )
            
            logger.info(f"✅ Successfully stored secret at {path}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to store secret at {path}: {e}")
            return False
    
    def create_snowflake_connections_file(self, output_path: str = "connections.toml") -> str:
        """
        Create connections.toml file for Snowflake CLI following enterprise pattern
        
        Args:
            output_path: Path to create the connections.toml file
            
        Returns:
            Path to the created connections.toml file
        """
        try:
            snowflake_creds = self.get_snowflake_credentials()
            
            # Create temporary file for private key
            import tempfile
            key_fd, key_path = tempfile.mkstemp(suffix='.p8', text=True)
            with os.fdopen(key_fd, 'w') as key_file:
                key_file.write(snowflake_creds['SNOWFLAKE_PRIVATE_KEY'])
            
            # Create connections.toml following enterprise format
            connections_content = f"""[connections.default]
account = "{snowflake_creds['SNOWFLAKE_ACCOUNT']}"
user = "{snowflake_creds['SNOWFLAKE_USER']}"
authenticator = "{snowflake_creds['SNOWFLAKE_AUTHENTICATOR']}"
private_key_path = "{key_path}"
private_key_passphrase = "{snowflake_creds['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE']}"
role = "{snowflake_creds['SNOWFLAKE_ROLE']}"
warehouse = "{snowflake_creds['SNOWFLAKE_WAREHOUSE']}"
database = "{snowflake_creds['SNOWFLAKE_DATABASE']}"
schema = "{snowflake_creds['SNOWFLAKE_SCHEMA']}"
"""
            
            # Write connections.toml
            with open(output_path, 'w') as f:
                f.write(connections_content)
            
            logger.info(f"✅ Created {output_path} for Snowflake CLI")
            return output_path
            
        except Exception as e:
            logger.error(f"❌ Failed to create connections.toml: {e}")
            raise

class EnvironmentSecretInjector:
    """Injects Vault secrets into environment variables"""
    
    def __init__(self, vault_manager: VaultSecretManager):
        self.vault = vault_manager
    
    def inject_tenable_secrets(self) -> None:
        """Inject Tenable secrets into environment variables"""
        try:
            credentials = self.vault.get_tenable_credentials()
            for key, value in credentials.items():
                os.environ[key] = value
            logger.info(f"✅ Injected Tenable secrets for {self.vault.environment}")
        except Exception as e:
            logger.error(f"❌ Failed to inject Tenable secrets: {e}")
            raise
    
    def inject_snowflake_secrets(self) -> None:
        """Inject Snowflake secrets into environment variables"""
        try:
            credentials = self.vault.get_snowflake_credentials()
            for key, value in credentials.items():
                os.environ[key] = value
            logger.info(f"✅ Injected Snowflake secrets for {self.vault.environment}")
        except Exception as e:
            logger.error(f"❌ Failed to inject Snowflake secrets: {e}")
            raise
    
    def inject_all_secrets(self) -> None:
        """Inject all required secrets for the pipeline"""
        logger.info(f"🔑 Injecting all secrets for {self.vault.environment} environment")
        
        self.inject_tenable_secrets()
        self.inject_snowflake_secrets()
        
        logger.info(f"✅ All secrets injected for {self.vault.environment}")

def main():
    """Main function for testing Vault integration"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Enterprise Vault Secret Manager")
    parser.add_argument("--action", choices=["test", "inject", "connections"], default="test",
                       help="Action to perform")
    parser.add_argument("--environment", default="dev", choices=["dev", "prod"],
                       help="Environment (dev, prod)")
    parser.add_argument("--auth-method", default="jwt",
                       choices=["jwt", "token", "userpass", "approle"],
                       help="Vault authentication method")
    
    args = parser.parse_args()
    
    # Initialize Vault manager with environment
    vault = VaultSecretManager(
        auth_method=args.auth_method,
        environment=args.environment
    )
    
    try:
        # Connect and authenticate
        if not vault.connect():
            sys.exit(1)
        
        if not vault.authenticate():
            sys.exit(1)
        
        if args.action == "test":
            # Test secret retrieval
            logger.info("🧪 Testing enterprise Vault integration...")
            
            try:
                tenable_creds = vault.get_tenable_credentials()
                logger.info(f"✅ Tenable credentials available for {args.environment}")
            except Exception as e:
                logger.warning(f"⚠️ Tenable credentials not available: {e}")
            
            try:
                snowflake_creds = vault.get_snowflake_credentials()
                logger.info(f"✅ Snowflake credentials available for {args.environment}")
            except Exception as e:
                logger.warning(f"⚠️ Snowflake credentials not available: {e}")
        
        elif args.action == "inject":
            # Inject secrets into environment
            injector = EnvironmentSecretInjector(vault)
            injector.inject_all_secrets()
            
            # Show that secrets are available (without revealing values)
            logger.info("🔐 Environment variables set:")
            secret_vars = [
                'TENABLE_ACCESS_KEY', 'TENABLE_SECRET_KEY',
                'SNOWFLAKE_ACCOUNT', 'SNOWFLAKE_USER', 'SNOWFLAKE_PRIVATE_KEY',
                'SNOWFLAKE_WAREHOUSE', 'SNOWFLAKE_DATABASE', 'SNOWFLAKE_SCHEMA', 'SNOWFLAKE_ROLE'
            ]
            
            for var in secret_vars:
                if os.getenv(var):
                    logger.info(f"  ✅ {var}=***")
                else:
                    logger.warning(f"  ❌ {var}=<not set>")
        
        elif args.action == "connections":
            # Create connections.toml file
            connections_file = vault.create_snowflake_connections_file()
            logger.info(f"✅ Created {connections_file} for Snowflake CLI")
        
        logger.info("✅ Enterprise Vault operations completed successfully")
        
    except Exception as e:
        logger.error(f"❌ Enterprise Vault operations failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main() 