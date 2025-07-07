# Snowflake Upload Script Usage Guide

This document explains how to use the refactored Snowflake upload script with selective data uploading capabilities.

## Overview

The `upload_to_snowflake.py` script has been refactored to provide separate functions for uploading assets and vulnerabilities, allowing you to copy only specific data types to Snowflake.

## Usage Options

### 1. Upload Both Assets and Vulnerabilities (Default)
```bash
# Using Python script directly
python3 automation/scripts/upload_to_snowflake.py

# Using shell script
bash automation/scripts/run_snowflake_copy.sh
```

### 2. Upload Assets Only
```bash
# Using Python script directly
python3 automation/scripts/upload_to_snowflake.py --assets-only

# Using shell script
bash automation/scripts/run_snowflake_copy.sh --assets-only
```

### 3. Upload Vulnerabilities Only
```bash
# Using Python script directly
python3 automation/scripts/upload_to_snowflake.py --vulnerabilities-only
# or
python3 automation/scripts/upload_to_snowflake.py --vulns-only

# Using shell script
bash automation/scripts/run_snowflake_copy.sh --vulnerabilities-only
```

### 4. Upload Single File
```bash
# Using Python script directly
python3 automation/scripts/upload_to_snowflake.py data/tenable_assets_20241218.ndjson

# Using shell script
bash automation/scripts/run_snowflake_copy.sh --file data/tenable_assets_20241218.ndjson
```

## Pipeline Integration

### GitLab CI Usage

You can now modify your GitLab CI pipeline to upload specific data types:

```yaml
# Upload assets only
upload_assets_only:
  script:
    - bash automation/scripts/run_snowflake_copy.sh --assets-only

# Upload vulnerabilities only  
upload_vulns_only:
  script:
    - bash automation/scripts/run_snowflake_copy.sh --vulnerabilities-only

# Upload both (default behavior)
upload_both:
  script:
    - bash automation/scripts/run_snowflake_copy.sh
```

### Environment Variables

The script uses the following environment variables:

**Required:**
- `SNOWFLAKE_USER`
- `SNOWFLAKE_ACCOUNT`
- `SNOWFLAKE_ROLE`
- `SNOWFLAKE_WAREHOUSE`
- `SNOWFLAKE_DATABASE`
- `SNOWFLAKE_SCHEMA`
- `SNOWFLAKE_PRIVATE_KEY_BASE64` OR `SNOWFLAKE_PRIVATE_KEY_PATH`

**Optional:**
- `SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64` OR `SNOWFLAKE_PRIVATE_KEY_PASSPHRASE`
- `SNOWFLAKE_STAGE_ASSETS` (default: `TENABLE_ASSET_STAGE`)
- `SNOWFLAKE_TABLE_ASSETS` (default: `TENABLE_ASSET_DATA`)
- `SNOWFLAKE_STAGE_VULNERABILITIES` (default: `TENABLE_VULNERABILITY_STAGE`)
- `SNOWFLAKE_TABLE_VULNERABILITIES` (default: `TENABLE_VULNERABILITY_DATA`)
- `TENABLE_DATA_DIR` (default: `data`)

## Function Details

### `upload_assets(data_dir='data')`
- Finds all files matching `*assets*.ndjson` pattern
- Uploads to `TENABLE_ASSET_STAGE` and copies to `TENABLE_ASSET_DATA` table
- Returns statistics: `{'files': count, 'records': count}`

### `upload_vulnerabilities(data_dir='data')`
- Finds all files matching `*vulnerabilities*.ndjson` pattern
- Uploads to `TENABLE_VULNERABILITY_STAGE` and copies to `TENABLE_VULNERABILITY_DATA` table
- Returns statistics: `{'files': count, 'records': count}`

### `upload_single_file(file_path)`
- Uploads a single file (legacy compatibility)
- Automatically determines file type and appropriate stage/table

## Error Handling

- Each function handles errors gracefully and continues processing other files
- Failed files are logged with error messages
- Statistics are still returned even if some files fail
- Warehouse activation is handled automatically

## Examples

### Local Testing
```bash
# Test assets only
python3 automation/scripts/upload_to_snowflake.py --assets-only

# Test vulnerabilities only
python3 automation/scripts/upload_to_snowflake.py --vulnerabilities-only

# Test single file
python3 automation/scripts/upload_to_snowflake.py data/tenable_assets_20241218.ndjson
```

### Pipeline Usage
```bash
# In your GitLab CI script
echo "Uploading assets to Snowflake..."
bash automation/scripts/run_snowflake_copy.sh --assets-only

echo "Uploading vulnerabilities to Snowflake..."
bash automation/scripts/run_snowflake_copy.sh --vulnerabilities-only
```

## Benefits

1. **Selective Uploading**: Upload only the data type you need
2. **Better Error Isolation**: Issues with one data type don't affect the other
3. **Flexible Pipeline**: Different pipeline stages for different data types
4. **Backward Compatibility**: Existing single-file uploads still work
5. **Clear Logging**: Separate logs for assets and vulnerabilities
6. **Statistics**: Detailed statistics for each data type 