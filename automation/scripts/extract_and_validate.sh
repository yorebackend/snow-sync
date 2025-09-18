#!/bin/bash
# Data extraction and validation script for Tenable data ingestion pipeline
# Extracts data from Tenable API and validates the results

set -e  # Exit on any error

DATA_DIR=${TENABLE_DATA_DIR:-"data"}
DAYS_AGO=${DAYS_AGO:-1}
BATCH_SIZE=${BATCH_SIZE:-1000}

# Control which data types to extract
EXTRACT_ASSETS=${EXTRACT_ASSETS:-"true"}
EXTRACT_VULNERABILITIES=${EXTRACT_VULNERABILITIES:-"true"}

echo "🚀 Starting Tenable data extraction..."

# Build the application
echo "🔨 Building Tenable data extraction application..."
go build -o tenable-data-ingestion main.go

# Create data directory
echo "📁 Creating data directory..."
mkdir -p $DATA_DIR

# Extract assets if enabled
if [ "$EXTRACT_ASSETS" = "true" ]; then
    echo "📊 Extracting asset data..."
    ./tenable-data-ingestion -type=assets -days_ago=$DAYS_AGO -output=$DATA_DIR -batch_size=$BATCH_SIZE -verbose=true
else
    echo "⏭️ Skipping asset extraction (EXTRACT_ASSETS=false)"
fi

# Add a small delay between exports to reduce API conflicts
if [ "$EXTRACT_ASSETS" = "true" ] && [ "$EXTRACT_VULNERABILITIES" = "true" ]; then
    echo "⏳ Waiting 30 seconds between exports to avoid API conflicts..."
    sleep 30
fi

# Extract vulnerabilities if enabled
if [ "$EXTRACT_VULNERABILITIES" = "true" ]; then
    echo "🔍 Extracting vulnerability data..."
    ./tenable-data-ingestion -type=vulnerabilities -days_ago=$DAYS_AGO -output=$DATA_DIR -batch_size=$BATCH_SIZE -verbose=true
else
    echo "⏭️ Skipping vulnerability extraction (EXTRACT_VULNERABILITIES=false)"
fi

echo "✅ Data extraction completed"

# Validate extracted files
echo "🔍 Validating extracted files..."
asset_files=$(find $DATA_DIR -name "*assets*.ndjson" | wc -l)
vuln_files=$(find $DATA_DIR -name "*vulnerabilities*.ndjson" | wc -l)

echo "Found $asset_files asset files and $vuln_files vulnerability files"

# Check if we have the expected files based on extraction settings
if [ "$EXTRACT_ASSETS" = "true" ] && [ $asset_files -eq 0 ]; then
    echo "❌ No asset files found but assets extraction was enabled"
    exit 1
fi

if [ "$EXTRACT_VULNERABILITIES" = "true" ] && [ $vuln_files -eq 0 ]; then
    echo "❌ No vulnerability files found but vulnerabilities extraction was enabled"
    exit 1
fi

echo "✅ File validation passed"

# Generate data summary
echo "📊 Data summary:"
total_assets=0
total_vulns=0

for file in $DATA_DIR/*assets*.ndjson; do
    if [ -f "$file" ]; then
        count=$(wc -l < "$file")
        size=$(du -h "$file" | cut -f1)
        echo "📁 $file: $count records, $size"
        total_assets=$((total_assets + count))
    fi
done

for file in $DATA_DIR/*vulnerabilities*.ndjson; do
    if [ -f "$file" ]; then
        count=$(wc -l < "$file")
        size=$(du -h "$file" | cut -f1)
        echo "📁 $file: $count records, $size"
        total_vulns=$((total_vulns + count))
    fi
done

echo "📈 Total: $total_assets assets, $total_vulns vulnerabilities"

# Validate minimum data requirements
if [ $total_assets -lt 100 ] && [ "$EXTRACT_ASSETS" = "true" ]; then
    echo "⚠️ Warning: Very few assets extracted ($total_assets)"
fi

if [ $total_vulns -lt 1000 ] && [ "$EXTRACT_VULNERABILITIES" = "true" ]; then
    echo "⚠️ Warning: Very few vulnerabilities extracted ($total_vulns)"
fi

echo "✅ Data extraction and validation completed successfully" 