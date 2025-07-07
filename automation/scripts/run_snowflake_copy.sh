#!/bin/bash
# Tenable Snowflake copy runner script
# Loops through NDJSON files and copies them to Snowflake

set -e  # Exit on any error

echo "Starting Tenable Snowflake copy process..."

# Check if data directory exists
if [ ! -d "data" ]; then
    echo "Error: data directory not found"
    exit 1
fi

# Check if Python script exists
if [ ! -f "automation/scripts/upload_to_snowflake.py" ]; then
    echo "Error: automation/scripts/upload_to_snowflake.py not found"
    exit 1
fi

# Control which data types to upload (default to both if not specified)
UPLOAD_ASSETS=${UPLOAD_ASSETS:-"true"}
UPLOAD_VULNERABILITIES=${UPLOAD_VULNERABILITIES:-"true"}

# Parse command line arguments
UPLOAD_ASSETS_ONLY=false
UPLOAD_VULNS_ONLY=false
SINGLE_FILE=""

while [[ $# -gt 0 ]]; do
    case $1 in
        --assets-only)
            UPLOAD_ASSETS_ONLY=true
            UPLOAD_ASSETS="true"
            UPLOAD_VULNERABILITIES="false"
            shift
            ;;
        --vulnerabilities-only|--vulns-only)
            UPLOAD_VULNS_ONLY=true
            UPLOAD_ASSETS="false"
            UPLOAD_VULNERABILITIES="true"
            shift
            ;;
        --file)
            SINGLE_FILE="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--assets-only] [--vulnerabilities-only|--vulns-only] [--file <filename>]"
            exit 1
            ;;
    esac
done

# Check for conflicting options
if [ "$UPLOAD_ASSETS_ONLY" = true ] && [ "$UPLOAD_VULNS_ONLY" = true ]; then
    echo "Error: Cannot specify both --assets-only and --vulnerabilities-only"
    exit 1
fi

# Determine which Python to use (virtual environment if available, otherwise system)
if [ -f "/tmp/venv/bin/python3" ]; then
    PYTHON_CMD="/tmp/venv/bin/python3"
    echo "Using Python from virtual environment: $PYTHON_CMD"
elif [ -f "/tmp/venv/bin/python" ]; then
    PYTHON_CMD="/tmp/venv/bin/python"
    echo "Using Python from virtual environment: $PYTHON_CMD"
else
    PYTHON_CMD="python3"
    echo "Using system Python: $PYTHON_CMD"
fi

# Build Python command with appropriate arguments
PYTHON_SCRIPT="$PYTHON_CMD automation/scripts/upload_to_snowflake.py"

# Debug: Print variables
echo "🔍 Debug info:"
echo "  SINGLE_FILE: '$SINGLE_FILE'"
echo "  UPLOAD_ASSETS_ONLY: '$UPLOAD_ASSETS_ONLY'"
echo "  UPLOAD_VULNS_ONLY: '$UPLOAD_VULNS_ONLY'"
echo "  UPLOAD_ASSETS: '$UPLOAD_ASSETS'"
echo "  UPLOAD_VULNERABILITIES: '$UPLOAD_VULNERABILITIES'"

if [ -n "$SINGLE_FILE" ]; then
    # Single file mode
    echo "Processing single file: $SINGLE_FILE"
    $PYTHON_SCRIPT "$SINGLE_FILE"
elif [ "$UPLOAD_ASSETS_ONLY" = true ] || [ "$UPLOAD_ASSETS" = "true" ] && [ "$UPLOAD_VULNERABILITIES" = "false" ]; then
    # Assets only mode
    echo "Uploading assets only..."
    $PYTHON_SCRIPT --assets-only
elif [ "$UPLOAD_VULNS_ONLY" = true ] || [ "$UPLOAD_ASSETS" = "false" ] && [ "$UPLOAD_VULNERABILITIES" = "true" ]; then
    # Vulnerabilities only mode
    echo "Uploading vulnerabilities only..."
    $PYTHON_SCRIPT --vulnerabilities-only
else
    # Default: upload both assets and vulnerabilities
    echo "Uploading both assets and vulnerabilities..."
    $PYTHON_SCRIPT
fi

echo "Tenable Snowflake copy completed!" 