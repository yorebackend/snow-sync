#!/bin/bash
"""
Helper script to convert Snowflake private key to base64 format
Usage: ./convert_private_key_to_base64.sh <path_to_private_key.p8>
"""

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

# Check if file path is provided
if [ $# -eq 0 ]; then
    print_error "Usage: $0 <path_to_private_key.p8>"
    echo ""
    echo "Example:"
    echo "  $0 /path/to/your/private_key.p8"
    echo ""
    echo "This will output the base64 encoded private key that you can use"
    echo "in your environment variables."
    exit 1
fi

PRIVATE_KEY_PATH="$1"

# Check if file exists
if [ ! -f "$PRIVATE_KEY_PATH" ]; then
    print_error "File not found: $PRIVATE_KEY_PATH"
    exit 1
fi

print_info "Converting private key to base64..."
print_info "File: $PRIVATE_KEY_PATH"

# Convert to base64
BASE64_KEY=$(cat "$PRIVATE_KEY_PATH" | base64 -w 0)

if [ $? -eq 0 ]; then
    print_success "Private key converted successfully!"
    echo ""
    print_info "Add this to your .env file:"
    echo ""
    echo "SNOWFLAKE_PRIVATE_KEY_BASE64=$BASE64_KEY"
    echo ""
    
    # Check if key has a passphrase
    if grep -q "ENCRYPTED" "$PRIVATE_KEY_PATH"; then
        print_warning "This private key appears to be encrypted with a passphrase."
        echo ""
        print_info "If you have a passphrase, convert it to base64 using:"
        echo ""
        echo "echo 'your_passphrase' | base64 -w 0"
        echo ""
        print_info "Then add to your .env file:"
        echo ""
        echo "SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64=<base64_encoded_passphrase>"
        echo ""
    else
        print_success "This private key is not encrypted (no passphrase needed)."
    fi
    
    # Show key length for verification
    KEY_LENGTH=${#BASE64_KEY}
    print_info "Base64 key length: $KEY_LENGTH characters"
    
    if [ $KEY_LENGTH -lt 100 ]; then
        print_warning "The base64 key seems very short. Please verify the conversion."
    fi
    
else
    print_error "Failed to convert private key to base64"
    exit 1
fi

echo ""
print_info "Next steps:"
echo "1. Copy the SNOWFLAKE_PRIVATE_KEY_BASE64 value above to your .env file"
echo "2. If you have a passphrase, convert it to base64 and add SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64"
echo "3. Set other required environment variables (see env.example)"
echo "4. Test your configuration" 