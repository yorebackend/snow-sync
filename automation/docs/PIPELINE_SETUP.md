# Tenable Data Ingestion Pipeline Setup

This document describes the complete pipeline for extracting Tenable data and uploading it to Snowflake with proper base64 encoded private key handling, based on the proven Bitsight implementation.

## Pipeline Overview

The pipeline consists of 5 stages:

1. **Validate** - Validate environment configuration and connectivity
2. **Extract** - Extract data from Tenable API (assets and vulnerabilities)
3. **Transform** - Validate and transform extracted data
4. **Upload** - Upload data to Snowflake (simplified approach)
5. **Verify** - Verify successful upload and data quality

## Environment Configuration

### Required Environment Variables

```bash
# Tenable API Configuration
TENABLE_ACCESS_KEY=your_tenable_access_key_here
TENABLE_SECRET_KEY=your_tenable_secret_key_here
TENABLE_BASE_URL=https://cloud.tenable.com
TENABLE_TIMEOUT=30s
TENABLE_CHUNK_SIZE=1000

# Snowflake Configuration
SNOWFLAKE_ACCOUNT=your_snowflake_account_here
SNOWFLAKE_USER=your_snowflake_user_here
SNOWFLAKE_ROLE=your_snowflake_role_here
SNOWFLAKE_WAREHOUSE=your_snowflake_warehouse_here
SNOWFLAKE_DATABASE=your_snowflake_database_here
SNOWFLAKE_SCHEMA=your_snowflake_schema_here

# Snowflake Private Key (Base64 Encoded)
SNOWFLAKE_PRIVATE_KEY_BASE64=your_base64_encoded_private_key_here
SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64=your_base64_encoded_passphrase_here  # Optional

# Optional Configuration
SNOWFLAKE_STAGE_ASSETS=TENABLE_ASSET_STAGE
SNOWFLAKE_STAGE_VULNERABILITIES=TENABLE_VULNERABILITY_STAGE
SNOWFLAKE_TABLE_ASSETS=TENABLE_ASSET_DATA
SNOWFLAKE_TABLE_VULNERABILITIES=TENABLE_VULNERABILITY_DATA
TENABLE_DATA_DIR=data
```

### Converting Private Key to Base64

Use the provided helper script to convert your private key to base64 format:

```bash
# Convert private key to base64
./automation/scripts/convert_private_key_to_base64.sh /path/to/your/private_key.p8

# Convert passphrase to base64 (if needed)
echo "your_passphrase" | base64 -w 0
```

## Pipeline Stages

### 1. Validate Stage

**Purpose**: Validate environment configuration and connectivity

**Checks**:
- All required environment variables are set
- Base64 encoded private key is valid
- Tenable API connectivity

**Script**: `validate_config` job in `.gitlab-ci.yml`

### 2. Extract Stage

**Purpose**: Extract data from Tenable API

**Process**:
- Build Go application
- Extract assets for the last day
- Extract vulnerabilities for the last day
- Split large files into 100MB chunks
- Validate JSON format

**Script**: `extract_tenable_data` job in `.gitlab-ci.yml`

**Output**: NDJSON files in `data/` directory

### 3. Transform Stage

**Purpose**: Validate and transform extracted data

**Process**:
- Count records in each file
- Validate data quality
- Check for required metadata fields
- Generate data summary

**Script**: `transform_data` job in `.gitlab-ci.yml`

### 4. Upload Stage

**Purpose**: Upload data to Snowflake (Simplified Approach)

**Process**:
- Connect to Snowflake using base64 encoded private key
- Upload files to appropriate stages using PUT command
- Copy data from stages to tables (optional)
- Uses proven Bitsight approach with `AUTO_COMPRESS=FALSE`

**Script**: `automation/scripts/upload_to_snowflake.py`

**Key Features**:
- **Single File Mode**: `python3 upload_to_snowflake.py <file_path>`
- **Batch Mode**: `python3 upload_to_snowflake.py` (processes all files)
- **No Compression**: Uses `AUTO_COMPRESS=FALSE` for reliability
- **Simple Error Handling**: Based on proven Bitsight implementation

### 5. Verify Stage

**Purpose**: Verify successful upload and data quality

**Checks**:
- Tables have expected number of records
- Recent data exists (last 1 day)
- Required fields are present
- Data quality validation

**Script**: `automation/scripts/verify_snowflake_upload.py`

## File Structure

```
tenable-data-ingestion/
├── .gitlab-ci.yml                    # Pipeline configuration
├── main.go                           # Main Go application
├── env.example                       # Environment variables template
├── automation/
│   ├── scripts/
│   │   ├── upload_to_snowflake.py    # Snowflake upload script (simplified)
│   │   ├── verify_snowflake_upload.py # Upload verification script
│   │   ├── convert_private_key_to_base64.sh # Helper script
│   │   └── test_snowflake_upload.py  # Test script
│   └── docs/
│       └── PIPELINE_SETUP.md         # This documentation
└── data/                             # Extracted data files
    ├── tenable_assets_YYYYMMDD.ndjson
    ├── tenable_vulnerabilities_YYYYMMDD.ndjson
    ├── tenable_vulnerabilities_YYYYMMDD_part002.ndjson
    └── ...
```

## Snowflake Setup

### Required Snowflake Objects

1. **Stages**:
   ```sql
   CREATE STAGE TENABLE_ASSET_STAGE;
   CREATE STAGE TENABLE_VULNERABILITY_STAGE;
   ```

2. **Tables** (optional - for COPY operations):
   ```sql
   CREATE TABLE TENABLE_ASSET_DATA (
       -- Asset fields will be auto-detected from JSON
   );
   
   CREATE TABLE TENABLE_VULNERABILITY_DATA (
       -- Vulnerability fields will be auto-detected from JSON
   );
   ```

### Base64 Private Key Authentication

The pipeline uses base64 encoded private keys for secure authentication (same as Bitsight):

1. **Private Key**: Convert your `.p8` file to base64
2. **Passphrase**: Convert your passphrase to base64 (if encrypted)
3. **Environment Variables**: Set `SNOWFLAKE_PRIVATE_KEY_BASE64` and optionally `SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64`

## Running the Pipeline

### Local Development

1. **Set up environment**:
   ```bash
   cp env.example .env
   # Edit .env with your credentials
   ```

2. **Convert private key**:
   ```bash
   ./automation/scripts/convert_private_key_to_base64.sh /path/to/private_key.p8
   ```

3. **Test extraction**:
   ```bash
   go build -o tenable-data-ingestion main.go
   ./tenable-data-ingestion -type=assets -days_ago=1 -verbose=true
   ./tenable-data-ingestion -type=vulnerabilities -days_ago=1 -verbose=true
   ```

4. **Test Snowflake upload**:
   ```bash
   # Test single file (like Bitsight)
   python3 automation/scripts/upload_to_snowflake.py data/tenable_assets_20250704.ndjson
   
   # Test batch mode
   python3 automation/scripts/upload_to_snowflake.py
   
   # Run test script
   python3 automation/scripts/test_snowflake_upload.py
   ```

### GitLab CI/CD

The pipeline runs automatically when code is pushed to the repository. Each stage depends on the previous stage's success.

## Upload Script Usage

### Single File Mode (Like Bitsight)

```bash
python3 automation/scripts/upload_to_snowflake.py <file_path>
```

**Example**:
```bash
python3 automation/scripts/upload_to_snowflake.py data/tenable_assets_20250704.ndjson
```

### Batch Mode

```bash
python3 automation/scripts/upload_to_snowflake.py
```

Processes all `.ndjson` files in the `data/` directory.

## Key Differences from Previous Version

1. **Simplified Structure**: Based on proven Bitsight implementation
2. **No Compression**: Uses `AUTO_COMPRESS=FALSE` for reliability
3. **Command-line Support**: Can handle single files or batch processing
4. **Reduced Complexity**: Removed complex validation and context setup
5. **Proven Approach**: Uses the same pattern as working Bitsight script

## Troubleshooting

### Common Issues

1. **Base64 Key Issues**:
   - Ensure private key is properly converted to base64
   - Check for line breaks or extra characters
   - Verify passphrase encoding if key is encrypted

2. **Snowflake Connection Issues**:
   - Verify account, user, and role permissions
   - Check warehouse is running
   - Ensure stages exist

3. **Tenable API Issues**:
   - Verify API keys are correct
   - Check API rate limits
   - Ensure network connectivity

### Testing

Use the test script to verify upload functionality:

```bash
python3 automation/scripts/test_snowflake_upload.py
```

### Debug Mode

Enable verbose logging by setting:
```bash
LOG_LEVEL=debug
```

## Security Considerations

1. **Private Key Storage**: Never commit private keys to version control
2. **Environment Variables**: Use GitLab CI/CD variables for sensitive data
3. **Base64 Encoding**: Provides additional obfuscation layer
4. **Network Security**: Ensure secure connections to both Tenable and Snowflake

## Performance Optimization

1. **File Splitting**: Large vulnerability files are automatically split into 100MB chunks
2. **Batch Processing**: Data is processed in configurable batch sizes
3. **Concurrent Downloads**: Multiple chunks are downloaded concurrently
4. **No Compression**: Uses `AUTO_COMPRESS=FALSE` for faster uploads

## Monitoring and Alerting

The pipeline provides detailed logging at each stage:
- ✅ Success indicators
- ❌ Error indicators  
- 📊 Data statistics
- 🔍 Validation results

Monitor pipeline execution through GitLab CI/CD interface or logs. 