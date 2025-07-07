#!/bin/bash
# Verification setup script for Tenable data ingestion pipeline
# Sets up Python environment for Snowflake verification

set -e  # Exit on any error

echo "🔍 Setting up verification environment..."

# Install system dependencies
echo "📦 Installing system dependencies..."
apt-get update && apt-get install -y gcc libffi-dev libssl-dev build-essential python3-dev

# Install Python dependencies
echo "🐍 Installing Python dependencies..."
pip install --upgrade pip
pip install snowflake-connector-python cryptography

echo "✅ Verification environment setup completed" 