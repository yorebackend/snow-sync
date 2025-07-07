#!/bin/bash
# Environment validation script for Tenable data ingestion pipeline
# Validates all required environment variables and API connectivity

set -e  # Exit on any error

echo "🔍 Validating environment configuration..."

# Check required environment variables
missing_vars=""

# Tenable API variables
if [ -z "$TENABLE_ACCESS_KEY" ]; then
    missing_vars="$missing_vars TENABLE_ACCESS_KEY"
fi

if [ -z "$TENABLE_SECRET_KEY" ]; then
    missing_vars="$missing_vars TENABLE_SECRET_KEY"
fi

# Snowflake variables
if [ -z "$SNOWFLAKE_ACCOUNT" ]; then
    missing_vars="$missing_vars SNOWFLAKE_ACCOUNT"
fi

if [ -z "$SNOWFLAKE_USER" ]; then
    missing_vars="$missing_vars SNOWFLAKE_USER"
fi

if [ -z "$SNOWFLAKE_ROLE" ]; then
    missing_vars="$missing_vars SNOWFLAKE_ROLE"
fi

if [ -z "$SNOWFLAKE_WAREHOUSE" ]; then
    missing_vars="$missing_vars SNOWFLAKE_WAREHOUSE"
fi

if [ -z "$SNOWFLAKE_DATABASE" ]; then
    missing_vars="$missing_vars SNOWFLAKE_DATABASE"
fi

if [ -z "$SNOWFLAKE_SCHEMA" ]; then
    missing_vars="$missing_vars SNOWFLAKE_SCHEMA"
fi

# Check for either base64 encoded key or key path
if [ -z "$SNOWFLAKE_PRIVATE_KEY_BASE64" ] && [ -z "$SNOWFLAKE_PRIVATE_KEY_PATH" ]; then
    missing_vars="$missing_vars SNOWFLAKE_PRIVATE_KEY_BASE64 or SNOWFLAKE_PRIVATE_KEY_PATH"
fi

if [ -n "$missing_vars" ]; then
    echo "❌ Missing required environment variables:$missing_vars"
    exit 1
fi

echo "✅ All required environment variables are set"

# Validate base64 encoded private key if provided
if [ -n "$SNOWFLAKE_PRIVATE_KEY_BASE64" ]; then
    if ! echo "$SNOWFLAKE_PRIVATE_KEY_BASE64" | base64 -d > /dev/null 2>&1; then
        echo "❌ SNOWFLAKE_PRIVATE_KEY_BASE64 is not valid base64"
        exit 1
    fi
    echo "✅ Base64 encoded private key is valid"
fi

# Validate private key file if provided
if [ -n "$SNOWFLAKE_PRIVATE_KEY_PATH" ]; then
    if [ ! -f "$SNOWFLAKE_PRIVATE_KEY_PATH" ]; then
        echo "❌ Private key file not found: $SNOWFLAKE_PRIVATE_KEY_PATH"
        exit 1
    fi
    echo "✅ Private key file exists: $SNOWFLAKE_PRIVATE_KEY_PATH"
fi

# Test Tenable API connectivity
echo "🔍 Testing Tenable API connectivity..."
response=$(curl -s -o /dev/null -w "%{http_code}" \
    -H "X-ApiKeys: accessKey=$TENABLE_ACCESS_KEY; secretKey=$TENABLE_SECRET_KEY" \
    "https://cloud.tenable.com/assets")

if [ "$response" = "200" ]; then
    echo "✅ Tenable API connectivity test passed"
else
    echo "❌ Tenable API connectivity test failed (HTTP $response)"
    exit 1
fi

echo "✅ Environment validation completed successfully" 