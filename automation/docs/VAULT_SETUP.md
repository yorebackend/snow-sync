# HashiCorp Vault Integration

This guide explains how to set up and use HashiCorp Vault for secure credential management in the Tenable data ingestion pipeline.

## 🔐 Why Use Vault?

**Security Benefits:**
- ✅ **Centralized secret management** - All credentials in one secure location
- ✅ **Encryption at rest and in transit** - Secrets are always encrypted
- ✅ **Access control and audit trails** - Know who accessed what and when
- ✅ **Secret rotation** - Automatically rotate credentials
- ✅ **No secrets in code or configs** - Remove hardcoded credentials

## 🛠️ Vault Installation & Setup

### Option 1: Download and Install Vault

1. **Download Vault** from [HashiCorp's website](https://www.vaultproject.io/downloads)
2. **Extract** the binary to a directory (e.g., `C:\HashiCorp\Vault\`)
3. **Add to PATH**:
   ```powershell
   # Add to system PATH (requires admin)
   [Environment]::SetEnvironmentVariable("Path", $env:Path + ";C:\HashiCorp\Vault", [EnvironmentVariableTarget]::Machine)
   
   # Or add to user PATH
   [Environment]::SetEnvironmentVariable("Path", $env:Path + ";C:\HashiCorp\Vault", [EnvironmentVariableTarget]::User)
   ```
4. **Restart PowerShell** and test:
   ```powershell
   vault --version
   ```

### Option 2: Using Package Manager

```powershell
# Using Chocolatey
choco install vault

# Using Scoop
scoop install vault
```

### Option 3: Docker (for development)

```bash
# Run Vault in development mode (NOT for production)
docker run --cap-add=IPC_LOCK -d --name=dev-vault -p 8200:8200 vault:latest

# Set environment variables
$env:VAULT_ADDR = "http://localhost:8200"
$env:VAULT_TOKEN = "hvs.CAESIGz7..."  # Token shown in docker logs
```

## 🏃‍♂️ Quick Start: Development Mode

For testing and development:

```powershell
# Start Vault in dev mode (stores data in memory)
vault server -dev

# In another terminal, set environment variables
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "hvs.CAESIGz7..."  # Root token from server output
```

## 🔧 Production Setup

### 1. Initialize Vault

```bash
# Start Vault server with config file
vault server -config=vault.hcl

# Initialize Vault (first time only)
vault operator init

# Unseal Vault (required after restart)
vault operator unseal <unseal_key_1>
vault operator unseal <unseal_key_2>
vault operator unseal <unseal_key_3>
```

### 2. Enable Authentication Methods

```bash
# Enable userpass authentication
vault auth enable userpass

# Create a user for the automation pipeline
vault write auth/userpass/users/tenable-automation \
    password=secure_password \
    policies=tenable-policy

# Enable AppRole for programmatic access
vault auth enable approle
vault write auth/approle/role/tenable-automation \
    token_policies=tenable-policy \
    token_ttl=1h \
    token_max_ttl=4h
```

### 3. Create Policies

```bash
# Create policy file
cat > tenable-policy.hcl << EOF
# Allow read access to Tenable secrets
path "secret/data/tenable/*" {
  capabilities = ["read"]
}

# Allow read access to Snowflake secrets
path "secret/data/snowflake/*" {
  capabilities = ["read"]
}

# Allow list operations
path "secret/metadata/*" {
  capabilities = ["list"]
}
EOF

# Apply the policy
vault policy write tenable-policy tenable-policy.hcl
```

### 4. Enable and Configure KV Engine

```bash
# Enable KV v2 secrets engine
vault secrets enable -path=secret kv-v2

# Or for KV v1
vault secrets enable -path=secret kv
```

## 🗝️ Store Secrets in Vault

### Store Tenable Credentials

```bash
# Production Tenable credentials
vault kv put secret/tenable/prod \
    access_key="your_prod_access_key" \
    secret_key="your_prod_secret_key"

# Development Tenable credentials
vault kv put secret/tenable/dev \
    access_key="your_dev_access_key" \
    secret_key="your_dev_secret_key"
```

### Store Snowflake Credentials

```bash
# Production Snowflake credentials
vault kv put secret/snowflake/prod \
    account="your_account.region" \
    user="your_username" \
    password="your_password" \
    warehouse="COMPUTE_WH" \
    database="TENABLE_DB" \
    schema="RAW" \
    role="TENABLE_ROLE"

# Development Snowflake credentials
vault kv put secret/snowflake/dev \
    account="your_dev_account.region" \
    user="your_dev_username" \
    password="your_dev_password" \
    warehouse="DEV_COMPUTE_WH" \
    database="TENABLE_DEV_DB" \
    schema="RAW" \
    role="DEV_TENABLE_ROLE"
```

## 🚀 Using Vault with Automation Pipeline

### Option 1: Vault Wrapper (Recommended)

Use the Vault wrapper to run scripts with automatic secret injection:

```bash
# Run transform script with Vault secrets
python automation/scripts/vault_wrapper.py transform --environment prod

# Run cleanup script
python automation/scripts/vault_wrapper.py cleanup --environment prod

# Check pipeline status
python automation/scripts/vault_wrapper.py status --environment prod

# Test Vault connection
python automation/scripts/vault_wrapper.py status --vault-test
```

### Option 2: Manual Secret Injection

```bash
# Inject secrets into environment variables
python automation/scripts/vault_config.py --action inject --environment prod

# Then run scripts normally
python automation/scripts/transform_tenable_data.py
python automation/scripts/cleanup_old_data.py
```

## 🔍 Testing and Troubleshooting

### Test Vault Connection

```bash
# Basic connection test
vault status

# Test secret retrieval
vault kv get secret/tenable/prod

# Test Python integration
python automation/scripts/vault_config.py --action test --environment prod
```

### Common Issues

#### 1. Vault Not in PATH

**Error**: `vault: command not found`

**Solution**:
```powershell
# Check current PATH
echo $env:PATH

# Find where Vault is installed
Get-ChildItem "C:\Program Files" -Recurse -Name "vault.exe" -ErrorAction SilentlyContinue

# Add correct path to environment
[Environment]::SetEnvironmentVariable("Path", $env:Path + ";C:\path\to\vault", [EnvironmentVariableTarget]::User)
```

## 📞 Fixing Your Current Issue

Based on your message, here's how to fix the Vault PATH issue:

```powershell
# Check if Vault is actually installed
Get-ChildItem "C:\" -Recurse -Name "vault.exe" -ErrorAction SilentlyContinue

# If found, add the directory to PATH
# Example: if found at C:\HashiCorp\Vault\vault.exe
$vaultPath = "C:\HashiCorp\Vault"
[Environment]::SetEnvironmentVariable("Path", $env:Path + ";$vaultPath", [EnvironmentVariableTarget]::User)

# Restart PowerShell and test
vault --version
```

If Vault is not installed, download it from: https://www.vaultproject.io/downloads

## 🔄 GitLab CI/CD Environment Variables

When using Vault with GitLab CI/CD, set these environment variables:

### Required Variables
```bash
VAULT_ADDR=https://your-vault-server:8200
```

### Authentication Variables (choose one method)

**Token Authentication:**
```bash
VAULT_TOKEN=hvs.CAESIGz7...
```

**Username/Password:**
```bash
VAULT_USERNAME=tenable-automation
VAULT_PASSWORD=secure_password
```

**AppRole:**
```bash
VAULT_ROLE_ID=role_id_here
VAULT_SECRET_ID=secret_id_here
```

### Optional Variables
```bash
USE_VAULT=true  # Enable Vault integration
CI_ENVIRONMENT_NAME=prod  # Environment for secret selection
```

## 📋 Best Practices

### Security
- ✅ **Use AppRole** for production automation
- ✅ **Rotate secrets regularly** using Vault's rotation features
- ✅ **Use least privilege policies** - only grant necessary permissions
- ✅ **Enable audit logging** to track access
- ✅ **Use TLS** for Vault server communication

### Operations
- ✅ **Monitor Vault health** and setup alerting
- ✅ **Backup Vault data** regularly
- ✅ **Test disaster recovery** procedures
- ✅ **Use separate environments** for dev/staging/prod
- ✅ **Implement secret rotation** workflows

### Development
- ✅ **Use dev mode** for local development only
- ✅ **Never commit Vault tokens** to code repositories
- ✅ **Use environment-specific secret paths**
- ✅ **Test Vault integration** in CI/CD pipelines
- ✅ **Have fallback mechanisms** for Vault unavailability

## 🆘 Troubleshooting Guide

### Problem: Vault binary not found

**Symptoms**: `vault: command not found` or similar

**Solution**:
1. Download Vault from HashiCorp website
2. Extract to a permanent location (e.g., `C:\HashiCorp\Vault\`)
3. Add directory to system PATH
4. Restart terminal/PowerShell
5. Test with `vault --version`

### Problem: Connection issues

**Symptoms**: Connection refused, timeout errors

**Solutions**:
1. Check if Vault server is running
2. Verify `VAULT_ADDR` environment variable
3. Test network connectivity: `telnet vault-server 8200`
4. Check firewall and proxy settings

### Problem: Authentication failures

**Symptoms**: Permission denied, invalid token

**Solutions**:
1. Verify credentials are correct
2. Check token hasn't expired
3. Ensure user/role has necessary policies
4. Test authentication manually: `vault auth -method=userpass username=user`

### Problem: Python import errors

**Symptoms**: `ModuleNotFoundError: No module named 'hvac'`

**Solution**:
```bash
pip install hvac
# or
pip install -r automation/scripts/requirements.txt
```

## 📞 Support

For Vault-specific issues:
- [HashiCorp Vault Documentation](https://www.vaultproject.io/docs)
- [Vault GitHub Issues](https://github.com/hashicorp/vault/issues)

For pipeline integration issues:
- Check automation logs in GitLab CI/CD
- Review Vault audit logs
- Contact your platform team

---

*This guide provides a complete setup for HashiCorp Vault integration with the Tenable data ingestion pipeline. Follow the steps carefully and test thoroughly before deploying to production.* 