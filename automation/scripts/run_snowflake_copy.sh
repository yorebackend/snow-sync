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

# Loop through all tenable files
for file in data/tenable_*.ndjson; do
    if [ -f "$file" ]; then
        echo "Processing file: $file"
        python3 automation/scripts/upload_to_snowflake.py "$file"
    fi
done

echo "Tenable Snowflake copy completed!" 