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

# Parse command line arguments
UPLOAD_ASSETS_ONLY=false
UPLOAD_VULNS_ONLY=false
SINGLE_FILE=""

while [[ $# -gt 0 ]]; do
    case $1 in
        --assets-only)
            UPLOAD_ASSETS_ONLY=true
            shift
            ;;
        --vulnerabilities-only|--vulns-only)
            UPLOAD_VULNS_ONLY=true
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

# Build Python command with appropriate arguments
PYTHON_CMD="python3 automation/scripts/upload_to_snowflake.py"

if [ -n "$SINGLE_FILE" ]; then
    # Single file mode
    echo "Processing single file: $SINGLE_FILE"
    $PYTHON_CMD "$SINGLE_FILE"
elif [ "$UPLOAD_ASSETS_ONLY" = true ]; then
    # Assets only mode
    echo "Uploading assets only..."
    $PYTHON_CMD --assets-only
elif [ "$UPLOAD_VULNS_ONLY" = true ]; then
    # Vulnerabilities only mode
    echo "Uploading vulnerabilities only..."
    $PYTHON_CMD --vulnerabilities-only
else
    # Default: upload both assets and vulnerabilities
    echo "Uploading both assets and vulnerabilities..."
    $PYTHON_CMD
fi

echo "Tenable Snowflake copy completed!" 