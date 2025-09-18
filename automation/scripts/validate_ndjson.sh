#!/bin/sh

echo "🔍 Validating .ndjson output..."

count=$(ls data/*.ndjson 2>/dev/null | wc -l)

if [ "$count" -eq 0 ]; then
  echo "❌ No .ndjson files found. Extraction failed."
  exit 1
else
  echo "✅ Found $count .ndjson file(s)."
fi
