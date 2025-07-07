#!/bin/bash
# Test script to verify Python environment and dependencies

set -e  # Exit on any error

echo "🔍 Testing Python environment..."

# Check if virtual environment exists
if [ -f "/tmp/venv/bin/python3" ]; then
    PYTHON_CMD="/tmp/venv/bin/python3"
    echo "✅ Found virtual environment: $PYTHON_CMD"
elif [ -f "/tmp/venv/bin/python" ]; then
    PYTHON_CMD="/tmp/venv/bin/python"
    echo "✅ Found virtual environment: $PYTHON_CMD"
else
    PYTHON_CMD="python3"
    echo "⚠️ Using system Python: $PYTHON_CMD"
fi

# Test Python version
echo "🐍 Python version:"
$PYTHON_CMD --version

# Test if required packages are installed
echo "📦 Testing required packages..."

# Test snowflake-connector-python
if $PYTHON_CMD -c "import snowflake.connector; print('✅ snowflake-connector-python is available')" 2>/dev/null; then
    echo "✅ snowflake-connector-python is working"
else
    echo "❌ snowflake-connector-python is not available"
    exit 1
fi

# Test cryptography
if $PYTHON_CMD -c "import cryptography; print('✅ cryptography is available')" 2>/dev/null; then
    echo "✅ cryptography is working"
else
    echo "❌ cryptography is not available"
    exit 1
fi

# Test base64
if $PYTHON_CMD -c "import base64; print('✅ base64 is available')" 2>/dev/null; then
    echo "✅ base64 is working"
else
    echo "❌ base64 is not available"
    exit 1
fi

# Test os
if $PYTHON_CMD -c "import os; print('✅ os is available')" 2>/dev/null; then
    echo "✅ os is working"
else
    echo "❌ os is not available"
    exit 1
fi

# Test sys
if $PYTHON_CMD -c "import sys; print('✅ sys is available')" 2>/dev/null; then
    echo "✅ sys is working"
else
    echo "❌ sys is not available"
    exit 1
fi

# Test glob
if $PYTHON_CMD -c "import glob; print('✅ glob is available')" 2>/dev/null; then
    echo "✅ glob is working"
else
    echo "❌ glob is not available"
    exit 1
fi

echo "✅ All Python environment tests passed!" 