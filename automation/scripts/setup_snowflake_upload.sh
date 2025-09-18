#!/bin/bash
# Snowflake upload setup script for Tenable data ingestion pipeline
# Sets up Python environment and prepares for Snowflake upload

set -e  # Exit on any error

DATA_DIR=${TENABLE_DATA_DIR:-"data"}

echo "📄 Setting up Snowflake upload environment..."

# Create virtual environment for Python dependencies
echo "🐍 Creating Python virtual environment..."
python3 -m venv /tmp/venv
. /tmp/venv/bin/activate

# Install Python dependencies for Snowflake upload
echo "📦 Installing Python dependencies..."
pip install snowflake-connector-python cryptography

# List files to be uploaded
echo "📁 Files to upload:"
ls -la $DATA_DIR/*.ndjson || echo "No NDJSON files found yet (this is OK before extraction)."

echo "✅ Snowflake upload environment setup completed" 