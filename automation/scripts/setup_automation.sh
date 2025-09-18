#!/bin/bash
# Tenable Automation Setup Script
# This script helps validate and prepare the automation environment

set -e

echo "🚀 Tenable Data Ingestion Automation Setup"
echo "========================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Function to print status
print_status() {
    if [ "$2" = "ok" ]; then
        echo -e "✅ $1"
    elif [ "$2" = "warn" ]; then
        echo -e "${YELLOW}⚠️  $1${NC}"
    else
        echo -e "${RED}❌ $1${NC}"
    fi
}

echo ""
echo "🔍 Checking Prerequisites..."

# Check Go installation
if command_exists go; then
    GO_VERSION=$(go version | cut -d' ' -f3)
    print_status "Go installed: $GO_VERSION" "ok"
else
    print_status "Go not found - required for data export" "error"
    echo "   Install from: https://golang.org/dl/"
fi

# Check Python installation
if command_exists python3; then
    PYTHON_VERSION=$(python3 --version)
    print_status "Python installed: $PYTHON_VERSION" "ok"
else
    print_status "Python3 not found - required for transformation scripts" "error"
fi

# Check pip installation
if command_exists pip3; then
    print_status "pip3 available" "ok"
else
    print_status "pip3 not found - needed for Python dependencies" "error"
fi

echo ""
echo "🏗️ Setting up directory structure..."

# Create necessary directories
mkdir -p tenable-go/data
mkdir -p automation/scripts
mkdir -p automation/docs
mkdir -p logs

print_status "Created directory structure" "ok"

echo ""
echo "📦 Installing Python dependencies..."

# Install Python dependencies
if [ -f "automation/scripts/requirements.txt" ]; then
    pip3 install -r automation/scripts/requirements.txt
    print_status "Python dependencies installed" "ok"
else
    print_status "requirements.txt not found" "warn"
    echo "   Creating basic requirements.txt..."
    cat > automation/scripts/requirements.txt << EOF
snowflake-connector-python>=3.0.0
snowflake-cli-labs[pandas,secure-local-storage]>=2.0.0
pandas>=2.0.0
EOF
    pip3 install -r automation/scripts/requirements.txt
    print_status "Basic Python dependencies installed" "ok"
fi

echo ""
echo "🔧 Building Go applications..."

# Build Go applications
cd tenable-go
if [ -f "go.mod" ]; then
    go mod tidy
    go build -o export-assets ./cmd/export-assets
    go build -o export-vulns ./cmd/export-vulns
    print_status "Go applications built successfully" "ok"
else
    print_status "go.mod not found in tenable-go directory" "error"
fi
cd ..

echo ""
echo "🔐 Environment Variables Check..."

# Check for required environment variables
ENV_VARS=(
    "TENABLE_ACCESS_KEY"
    "TENABLE_SECRET_KEY"
    "SNOWFLAKE_ACCOUNT"
    "SNOWFLAKE_USER"
    "SNOWFLAKE_PASSWORD"
    "SNOWFLAKE_WAREHOUSE"
    "SNOWFLAKE_DATABASE"
    "SNOWFLAKE_SCHEMA"
    "SNOWFLAKE_ROLE"
)

MISSING_VARS=()

for var in "${ENV_VARS[@]}"; do
    if [ -z "${!var}" ]; then
        MISSING_VARS+=("$var")
    else
        print_status "$var is set" "ok"
    fi
done

if [ ${#MISSING_VARS[@]} -gt 0 ]; then
    echo ""
    echo -e "${YELLOW}⚠️  Missing Environment Variables:${NC}"
    for var in "${MISSING_VARS[@]}"; do
        echo "   - $var"
    done
    echo ""
    echo "📝 To set environment variables:"
    echo "   export TENABLE_ACCESS_KEY=your_key"
    echo "   export TENABLE_SECRET_KEY=your_secret"
    echo "   # ... etc"
    echo ""
    echo "   Or create a .env file in tenable-go/ directory"
fi

echo ""
echo "🧪 Testing Basic Functionality..."

# Test Go applications (dry run)
if [ -f "tenable-go/export-assets" ] && [ -n "$TENABLE_ACCESS_KEY" ]; then
    echo "Testing asset export (this may take a moment)..."
    cd tenable-go
    timeout 30s ./export-assets --help >/dev/null 2>&1 && print_status "Asset export tool working" "ok" || print_status "Asset export tool test failed" "warn"
    timeout 30s ./export-vulns --help >/dev/null 2>&1 && print_status "Vulnerability export tool working" "ok" || print_status "Vulnerability export tool test failed" "warn"
    cd ..
fi

# Test Python scripts
if command_exists python3; then
    python3 -c "import snowflake.connector; print('Snowflake connector working')" 2>/dev/null && print_status "Snowflake Python connector working" "ok" || print_status "Snowflake Python connector issue" "warn"
fi

echo ""
echo "📋 Setup Summary"
echo "================"

if [ ${#MISSING_VARS[@]} -eq 0 ] && command_exists go && command_exists python3; then
    echo -e "${GREEN}✅ Setup appears complete!${NC}"
    echo ""
    echo "🚀 Next Steps:"
    echo "1. Set up GitLab CI/CD environment variables"
    echo "2. Create Snowflake tables using docs/AUTOMATION_SETUP.md"
    echo "3. Configure GitLab pipeline schedule"
    echo "4. Test the pipeline manually"
else
    echo -e "${YELLOW}⚠️  Setup needs attention${NC}"
    echo ""
    echo "🔧 Required Actions:"
    if ! command_exists go; then
        echo "- Install Go (https://golang.org/dl/)"
    fi
    if ! command_exists python3; then
        echo "- Install Python 3"
    fi
    if [ ${#MISSING_VARS[@]} -gt 0 ]; then
        echo "- Set missing environment variables"
    fi
fi

echo ""
echo "📚 Documentation:"
echo "- Full setup guide: automation/docs/AUTOMATION_SETUP.md"
echo "- Go tools guide: tenable-go/README.md"
echo ""

# Create a sample .env file if it doesn't exist
if [ ! -f "tenable-go/.env" ] && [ ! -f "tenable-go/config.example" ]; then
    echo "📝 Creating sample .env file..."
    cat > tenable-go/.env.example << EOF
# Tenable API Credentials
TENABLE_ACCESS_KEY=your_access_key_here
TENABLE_SECRET_KEY=your_secret_key_here

# Snowflake Connection (optional for local testing)
SNOWFLAKE_ACCOUNT=your_account.region
SNOWFLAKE_USER=your_username
SNOWFLAKE_PASSWORD=your_password
SNOWFLAKE_WAREHOUSE=COMPUTE_WH
SNOWFLAKE_DATABASE=TENABLE_DB
SNOWFLAKE_SCHEMA=RAW
SNOWFLAKE_ROLE=TENABLE_ROLE
EOF
    print_status "Created .env.example file" "ok"
fi

echo "🎉 Setup script completed!" 