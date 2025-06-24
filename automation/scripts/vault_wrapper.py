#!/usr/bin/env python3
"""
Vault Wrapper for Automation Scripts

This script loads secrets from Vault and runs the automation scripts
with the proper environment variables set.
"""

import os
import sys
import subprocess
import logging
from pathlib import Path

# Add current directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

try:
    from vault_config import VaultSecretManager, EnvironmentSecretInjector
except ImportError as e:
    print(f"❌ Failed to import vault_config: {e}")
    print("Make sure vault_config.py is in the same directory and hvac is installed")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class VaultAutomationWrapper:
    """Wrapper that loads Vault secrets and runs automation scripts"""
    
    def __init__(self, environment: str = "prod", auth_method: str = "token"):
        """
        Initialize wrapper
        
        Args:
            environment: Environment to load secrets for (prod, dev, staging)
            auth_method: Vault authentication method
        """
        self.environment = environment
        self.auth_method = auth_method
        self.vault_manager = None
        self.injector = None
        
        # Script mapping
        self.scripts = {
            'transform': 'transform_tenable_data.py',
            'cleanup': 'cleanup_old_data.py',
            'status': 'check_pipeline_status.py'
        }
    
    def setup_vault(self) -> bool:
        """
        Setup Vault connection and authentication
        
        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"🗝️ Setting up Vault for {self.environment} environment")
            
            # Initialize Vault manager
            self.vault_manager = VaultSecretManager(auth_method=self.auth_method)
            
            # Connect to Vault
            if not self.vault_manager.connect():
                logger.error("❌ Failed to connect to Vault")
                return False
            
            # Authenticate
            if not self.vault_manager.authenticate():
                logger.error("❌ Failed to authenticate with Vault")
                return False
            
            # Setup injector
            self.injector = EnvironmentSecretInjector(self.vault_manager)
            
            logger.info("✅ Vault setup completed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Vault setup failed: {e}")
            return False
    
    def load_secrets(self) -> bool:
        """
        Load secrets from Vault into environment variables
        
        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"🔑 Loading secrets for {self.environment}")
            
            if not self.injector:
                logger.error("❌ Vault not properly initialized")
                return False
            
            # Inject all secrets
            self.injector.inject_all_secrets(self.environment)
            
            # Verify secrets are loaded
            required_secrets = [
                'TENABLE_ACCESS_KEY', 'TENABLE_SECRET_KEY',
                'SNOWFLAKE_ACCOUNT', 'SNOWFLAKE_USER', 'SNOWFLAKE_PASSWORD',
                'SNOWFLAKE_WAREHOUSE', 'SNOWFLAKE_DATABASE', 'SNOWFLAKE_SCHEMA', 'SNOWFLAKE_ROLE'
            ]
            
            missing_secrets = [secret for secret in required_secrets if not os.getenv(secret)]
            
            if missing_secrets:
                logger.error(f"❌ Missing required secrets: {missing_secrets}")
                return False
            
            logger.info("✅ All secrets loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to load secrets: {e}")
            return False
    
    def run_script(self, script_name: str, args: list = None) -> int:
        """
        Run automation script with Vault-provided secrets
        
        Args:
            script_name: Name of script to run (transform, cleanup, status)
            args: Additional arguments to pass to script
            
        Returns:
            Exit code of the script
        """
        if script_name not in self.scripts:
            logger.error(f"❌ Unknown script: {script_name}")
            logger.info(f"Available scripts: {list(self.scripts.keys())}")
            return 1
        
        script_file = self.scripts[script_name]
        script_path = Path(__file__).parent / script_file
        
        if not script_path.exists():
            logger.error(f"❌ Script not found: {script_path}")
            return 1
        
        try:
            logger.info(f"🚀 Running {script_name} script with Vault secrets")
            
            # Prepare command
            cmd = [sys.executable, str(script_path)]
            if args:
                cmd.extend(args)
            
            # Run script with current environment (including Vault secrets)
            logger.info(f"📝 Command: {' '.join(cmd)}")
            result = subprocess.run(cmd, env=os.environ.copy())
            
            if result.returncode == 0:
                logger.info(f"✅ {script_name} script completed successfully")
            else:
                logger.error(f"❌ {script_name} script failed with exit code {result.returncode}")
            
            return result.returncode
            
        except Exception as e:
            logger.error(f"❌ Failed to run {script_name} script: {e}")
            return 1
    
    def run_pipeline_stage(self, stage: str) -> int:
        """
        Run a complete pipeline stage with proper secret management
        
        Args:
            stage: Pipeline stage (transform, cleanup, status)
            
        Returns:
            Exit code
        """
        logger.info(f"🔄 Running pipeline stage: {stage}")
        
        # Setup Vault and load secrets
        if not self.setup_vault():
            return 1
        
        if not self.load_secrets():
            return 1
        
        # Run the specified stage
        return self.run_script(stage)

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Vault-enabled automation wrapper")
    parser.add_argument("script", choices=["transform", "cleanup", "status", "all"],
                       help="Script to run or 'all' for status check")
    parser.add_argument("--environment", default="prod",
                       help="Environment (prod, dev, staging)")
    parser.add_argument("--auth-method", default="token",
                       choices=["token", "userpass", "approle"],
                       help="Vault authentication method")
    parser.add_argument("--vault-test", action="store_true",
                       help="Test Vault connection only")
    
    args = parser.parse_args()
    
    try:
        wrapper = VaultAutomationWrapper(
            environment=args.environment,
            auth_method=args.auth_method
        )
        
        if args.vault_test:
            # Test Vault connection only
            logger.info("🧪 Testing Vault connection...")
            if wrapper.setup_vault():
                logger.info("✅ Vault connection test passed")
                return 0
            else:
                logger.error("❌ Vault connection test failed")
                return 1
        
        # Run the requested script(s)
        if args.script == "all":
            # Run status check
            exit_code = wrapper.run_pipeline_stage("status")
        else:
            exit_code = wrapper.run_pipeline_stage(args.script)
        
        return exit_code
        
    except KeyboardInterrupt:
        logger.info("🛑 Interrupted by user")
        return 130
    except Exception as e:
        logger.error(f"❌ Wrapper failed: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main()) 